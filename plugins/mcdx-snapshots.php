<?php
/**
 * Plugin Name: Istantanee del sito
 * Description: Crea e ripristina istantanee di file e database. Le operazioni le esegue il server (mcdx).
 * Version: 1.1
 * Author: Memcodex – https://mcdx.dev
 * License: GPL-2.0-or-later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 */
if (!defined('ABSPATH')) { exit; }
define('MCDX_SNAP_DIR', '__QDIR__');

add_action('admin_menu', function () {
    add_management_page('Istantanee del sito', 'Istantanee', 'manage_options', 'mcdx-istantanee', 'mcdx_snap_page');
});
add_action('admin_post_mcdx_snap', 'mcdx_snap_handle');
add_action('admin_bar_menu', function ($bar) {
    if (!current_user_can('manage_options')) { return; }
    $bar->add_node(array('id' => 'mcdx-snap', 'title' => 'Istantanee',
        'href' => admin_url('tools.php?page=mcdx-istantanee')));
}, 90);

// esito delle operazioni chieste dal pannello: avviso alla prima pagina della bacheca dopo la fine, anche dopo un
// nuovo accesso (il ripristino del database riporta indietro anche le sessioni). L'ultimo esito visto sta nella
// cartella del server, non nel database, così il ripristino non lo cancella.
add_action('admin_notices', function () {
    if (!current_user_can('manage_options')) { return; }
    $st = mcdx_snap_status();
    if (!$st || empty($st['cronologia'])) { return; }
    $me = wp_get_current_user()->user_login;
    $file = MCDX_SNAP_DIR . '/visto-' . md5($me);
    $chiave = function ($h) { return md5($h['data'] . '|' . $h['utente'] . '|' . $h['azione'] . '|' . $h['esito'] . '|' . $h['dettaglio']); };
    $ultimo = is_readable($file) ? trim((string) file_get_contents($file)) : '';
    $nuovi = array();
    foreach ($st['cronologia'] as $h) {   // dalla più recente
        if ($ultimo === '' || $chiave($h) === $ultimo) { break; }
        if ($h['utente'] === $me && (strpos($h['azione'], 'ripristino') === 0 || $h['esito'] !== 'ok')) { $nuovi[] = $h; }
    }
    @file_put_contents($file, $chiave($st['cronologia'][0]), LOCK_EX);
    foreach (array_reverse($nuovi) as $h) {
        $ok = $h['esito'] === 'ok';
        $f = strpos($h['azione'], 'istantanea') === 0 ? 'a' : 'o';   // istantanea creata, ripristino completato
        $testo = ucfirst($h['azione']) . ($ok ? ' completat' . $f : ($h['esito'] === 'rifiutato' ? ' rifiutat' . $f : ' non riuscit' . $f));
        printf('<div class="notice notice-%s is-dismissible"><p><strong>%s</strong> (%s): %s. <a href="%s">Istantanee</a></p></div>',
            $ok ? 'success' : 'error', esc_html($testo), esc_html($h['data']), esc_html($h['dettaglio']),
            esc_url(admin_url('tools.php?page=mcdx-istantanee')));
    }
});

function mcdx_snap_status() {
    $f = MCDX_SNAP_DIR . '/status.json';
    if (!is_readable($f)) { return null; }
    $j = json_decode((string) file_get_contents($f), true);
    return is_array($j) ? $j : null;
}

function mcdx_snap_pending() {
    $out = array();
    foreach ((array) glob(MCDX_SNAP_DIR . '/requests/*.json') as $f) {
        $j = json_decode((string) @file_get_contents($f), true);
        if (is_array($j)) { $out[] = $j; }
    }
    return $out;
}

function mcdx_snap_handle() {
    if (!current_user_can('manage_options')) { wp_die('Permesso negato.'); }
    check_admin_referer('mcdx_snap');
    $azione = sanitize_key(isset($_POST['azione']) ? $_POST['azione'] : '');
    $req = array('azione' => $azione, 'utente' => wp_get_current_user()->user_login, 'ora' => time());
    if ($azione === 'crea') {
        $req['nota'] = mb_substr(sanitize_text_field(wp_unslash(isset($_POST['nota']) ? $_POST['nota'] : '')), 0, 100);
        $req['remoto'] = !empty($_POST['remoto']);
    } elseif ($azione === 'ripristina') {
        $req['id'] = preg_replace('/[^0-9a-f-]/', '', strtolower((string) (isset($_POST['id']) ? $_POST['id'] : '')));
        $req['cosa'] = (isset($_POST['cosa']) && $_POST['cosa'] === 'tutto') ? 'tutto' : 'file';
    } elseif ($azione !== 'aggiorna') {
        wp_die('Azione non valida.');
    }
    if (count(mcdx_snap_pending()) >= 3) { wp_die('Ci sono già operazioni in attesa: riprova tra un minuto.'); }
    wp_mkdir_p(MCDX_SNAP_DIR . '/requests');
    file_put_contents(MCDX_SNAP_DIR . '/requests/' . time() . '-' . wp_generate_password(6, false) . '.json',
        wp_json_encode($req), LOCK_EX);
    wp_safe_redirect(admin_url('tools.php?page=mcdx-istantanee&inviata=1'));
    exit;
}

function mcdx_snap_date($id) {
    if (preg_match('/^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})/', $id, $m)) {
        return "$m[3]/$m[2]/$m[1] $m[4]:$m[5]";
    }
    return $id;
}

function mcdx_snap_button($id, $cosa, $label, $confirm) {
    echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '" style="display:inline" onsubmit="return confirm(' . esc_attr(wp_json_encode($confirm)) . ')">';
    wp_nonce_field('mcdx_snap');
    echo '<input type="hidden" name="action" value="mcdx_snap"><input type="hidden" name="azione" value="ripristina">';
    echo '<input type="hidden" name="id" value="' . esc_attr($id) . '"><input type="hidden" name="cosa" value="' . esc_attr($cosa) . '">';
    echo '<button class="button button-small">' . esc_html($label) . '</button></form> ';
}

function mcdx_snap_page() {
    if (!current_user_can('manage_options')) { return; }
    $st = mcdx_snap_status();
    $pending = mcdx_snap_pending();
    echo '<div class="wrap"><h1>Istantanee del sito</h1>';
    if (!$st) {
        echo '<div class="notice notice-warning"><p>Il server non ha ancora attivato le istantanee per questo sito (mcdx snap-plugin ' . esc_html(wp_parse_url(home_url(), PHP_URL_HOST)) . ' on).</p></div></div>';
        return;
    }
    if ($pending) {
        echo '<div class="notice notice-info"><p><strong>Operazione in corso:</strong> il server la esegue entro un minuto. La pagina si aggiorna da sola.</p></div>';
        echo '<script>setTimeout(function(){ location.href = location.href.replace(/&inviata=1/, ""); }, 15000);</script>';
    }
    echo '<p>Un\'istantanea è una copia di file e database da cui tornare indietro in pochi secondi. Creane una prima di cambiare tema, plugin o contenuti importanti.</p>';

    echo '<h2>Nuova istantanea</h2><form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">';
    wp_nonce_field('mcdx_snap');
    echo '<input type="hidden" name="action" value="mcdx_snap"><input type="hidden" name="azione" value="crea">';
    echo '<input type="text" name="nota" maxlength="100" class="regular-text" placeholder="Nota, es. prima del nuovo tema"> ';
    if (!empty($st['bucket'])) {
        echo '<label><input type="checkbox" name="remoto" value="1"> salva nel bucket dei backup (fuori dal server)</label> ';
    }
    submit_button('Crea istantanea', 'primary', 'submit', false);
    echo '</form>';

    $dbok = !empty($st['ripristino_db']);
    echo '<h2>Sul server</h2>';
    if (empty($st['locali'])) {
        echo '<p>Nessuna istantanea.</p>';
    } else {
        echo '<table class="widefat striped"><thead><tr><th>Data</th><th>Nota</th><th>Spazio</th><th>Ripristino</th></tr></thead><tbody>';
        foreach (array_reverse($st['locali']) as $s) {
            echo '<tr><td>' . esc_html(mcdx_snap_date($s['id'])) . '</td><td>' . esc_html($s['nota']) . '</td><td>' . esc_html($s['spazio']) . '</td><td>';
            mcdx_snap_button($s['id'], 'file', 'Solo codice e file', 'Riportare tema, plugin e file a questa istantanea? Il database (contenuti, ordini) non viene toccato.');
            if ($dbok) {
                mcdx_snap_button($s['id'], 'tutto', 'Tutto', 'Riportare file E DATABASE a questa istantanea? Tutto ciò che è cambiato dopo (contenuti, utenti, commenti) andrà perso.');
            }
            echo '</td></tr>';
        }
        echo '</tbody></table>';
        if (!$dbok) {
            echo '<p class="description">Negozio aperto al pubblico: dal pannello si può ripristinare solo il codice, per non perdere ordini e clienti.</p>';
        }
    }
    if (!empty($st['bucket'])) {
        echo '<h2>Nel bucket</h2>';
        if (empty($st['remote'])) {
            echo '<p>Nessuna istantanea.</p>';
        } else {
            echo '<table class="widefat striped"><thead><tr><th>Data</th><th>Nota</th><th>Ripristino</th></tr></thead><tbody>';
            foreach (array_reverse($st['remote']) as $s) {
                echo '<tr><td>' . esc_html($s['data']) . '</td><td>' . esc_html($s['nota']) . '</td><td>';
                if ($dbok) {
                    mcdx_snap_button($s['id'], 'tutto', 'Tutto', 'Riportare file E DATABASE a questa istantanea? Tutto ciò che è cambiato dopo andrà perso.');
                } else {
                    echo '<span class="description">solo dal server</span>';
                }
                echo '</td></tr>';
            }
            echo '</tbody></table>';
        }
    }
    echo '<h2>Cronologia</h2>';
    if (empty($st['cronologia'])) {
        echo '<p>Nessuna operazione.</p>';
    } else {
        echo '<table class="widefat striped"><thead><tr><th>Data</th><th>Chi</th><th>Operazione</th><th>Esito</th><th>Dettaglio</th></tr></thead><tbody>';
        foreach ($st['cronologia'] as $h) {
            echo '<tr><td>' . esc_html($h['data']) . '</td><td>' . esc_html($h['utente']) . '</td><td>' . esc_html($h['azione']) . '</td><td>' . esc_html($h['esito']) . '</td><td>' . esc_html($h['dettaglio']) . '</td></tr>';
        }
        echo '</tbody></table>';
    }
    echo '<p class="description">Aggiornato: ' . esc_html($st['aggiornato']) . '</p></div>';
}
