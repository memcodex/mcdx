<?php
/**
 * Plugin Name: Moduli (mcdx)
 * Description: Moduli di contatto che funzionano anche sulla copia statica del sito: l'invio passa dal servizio moduli configurato con mcdx (sul server, su Scaleway o su Cloudflare), con antispam Turnstile. Si inseriscono con lo shortcode [mcdx_form id="contatti"].
 * Version: 1.0
 * Author: Memcodex – https://mcdx.dev
 * License: GPL-2.0-or-later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 * Requires PHP: 7.0
 * Author: mcdx
 */
if (!defined('ABSPATH')) { exit; }

const MCDX_FORMS_TYPES = ['text', 'email', 'tel', 'url', 'number', 'date', 'textarea', 'select', 'radio', 'checkbox', 'checkboxes', 'privacy'];

function mcdx_forms_all() { $f = get_option('mcdx_forms', []); return is_array($f) ? $f : []; }
function mcdx_forms_cfg() {
    $c = get_option('mcdx_forms_cfg', []);
    if (is_string($c)) { $c = json_decode($c, true); }
    $d = ['endpoint' => '', 'sitekey' => '', 'site' => '', 'hits' => 0];
    return is_array($c) ? $c + $d : $d;
}
/* Frasi del modulo nella lingua del sito: italiano per i siti in italiano, inglese per gli altri. */
function mcdx_forms_t() {
    $it = strpos((string) get_locale(), 'it') === 0;
    return $it ? [
        'lang' => 'it', 'sending' => 'Invio in corso…', 'failed' => 'Invio non riuscito.',
        'offline' => 'Invio non riuscito: controlla la connessione e riprova.',
        'down' => 'Al momento non riusciamo a ricevere il messaggio. ', 'write' => 'Scrivici a ', 'or' => ' oppure ',
        'call' => 'chiamaci al ', 'subject' => 'Messaggio dal sito ', 'yes' => 'sì',
        'hp' => 'Non compilare', 'copy' => 'Inviami una copia del messaggio',
    ] : [
        'lang' => 'en', 'sending' => 'Sending…', 'failed' => 'Sending failed.',
        'offline' => 'Sending failed: check your connection and try again.',
        'down' => "We can't receive your message right now. ", 'write' => 'Email us at ', 'or' => ' or ',
        'call' => 'call us on ', 'subject' => 'Message from the website ', 'yes' => 'yes',
        'hp' => 'Do not fill in', 'copy' => 'Send me a copy of my message',
    ];
}
function mcdx_forms_qdir() { return dirname(rtrim(ABSPATH, '/')) . '/tmp/mcdx'; }
function mcdx_forms_touch() {   // il server allinea i moduli entro un minuto e ripubblica la copia statica
    $q = mcdx_forms_qdir();
    if (is_dir($q)) {
        @file_put_contents($q . '/forms-sync', (string) time());
        @file_put_contents($q . '/static-dirty', (string) time());
    }
}

/* ------------------------------------------------------------------ definizione dei campi */

function mcdx_forms_example() {
    $privacy = function_exists('get_privacy_policy_url') && get_privacy_policy_url() ? get_privacy_policy_url() : home_url('/privacy-policy/');
    $privacy = wp_make_link_relative($privacy);
    return "text* nome | Nome e cognome\nemail* email | Email\ntel telefono | Telefono\ntextarea* messaggio | Messaggio\n"
         . "privacy* privacy | Ho letto l'<a href=\"{$privacy}\" target=\"_blank\">informativa sulla privacy</a>";
}

/** Converte il testo dei campi in definizioni; restituisce [campi, errori] */
function mcdx_forms_parse($src) {
    $fields = []; $errors = []; $names = [];
    $allowed = ['a' => ['href' => true, 'target' => true, 'rel' => true], 'strong' => [], 'em' => [], 'br' => []];
    foreach (preg_split('/\R/', (string) $src) as $i => $line) {
        $line = trim($line);
        if ($line === '' || $line[0] === '#') { continue; }
        $n = $i + 1;
        $parts = array_map('trim', explode('|', $line));
        if (!preg_match('/^([a-z]+)(\*?)\s*([a-z0-9_]*)$/i', $parts[0], $m)) {
            $errors[] = "Riga {$n}: inizia con tipo e nome del campo, per esempio: text* nome | Nome";
            continue;
        }
        $type = strtolower($m[1]);
        $name = strtolower($m[3]);
        if (!in_array($type, MCDX_FORMS_TYPES, true)) {
            $errors[] = "Riga {$n}: tipo \"{$type}\" sconosciuto (ammessi: " . implode(', ', MCDX_FORMS_TYPES) . ')';
            continue;
        }
        if ($name === '' && $type === 'privacy') { $name = 'privacy'; }
        if ($name === '' || strlen($name) > 40) { $errors[] = "Riga {$n}: manca il nome del campo (lettere minuscole, numeri e _)"; continue; }
        if (isset($names[$name])) { $errors[] = "Riga {$n}: il nome \"{$name}\" è già usato"; continue; }
        $names[$name] = true;
        $label = isset($parts[1]) && $parts[1] !== '' ? wp_kses($parts[1], $allowed) : ucfirst(str_replace('_', ' ', $name));
        $extra = isset($parts[2]) ? $parts[2] : '';
        $f = [
            'type' => $type, 'name' => $name, 'label' => $label,
            'label_text' => trim(wp_strip_all_tags($label)), 'required' => $m[2] === '*' || $type === 'privacy',
            'options' => [], 'placeholder' => '',
        ];
        if (in_array($type, ['select', 'radio', 'checkboxes'], true)) {
            $f['options'] = array_values(array_filter(array_map(function ($o) { return trim(wp_strip_all_tags($o)); }, explode(',', $extra)), 'strlen'));
            if (!$f['options']) { $errors[] = "Riga {$n}: elenca le scelte dopo la seconda barra, separate da virgole"; continue; }
        } else {
            $f['placeholder'] = wp_strip_all_tags($extra);
        }
        $fields[] = $f;
    }
    if (!$fields && !$errors) { $errors[] = 'Il modulo non ha campi.'; }
    if (count($fields) > 30) { $errors[] = 'Massimo 30 campi.'; }
    return [$fields, $errors];
}

function mcdx_forms_source($fields) {   // dalle definizioni di nuovo al testo modificabile
    $out = [];
    foreach ($fields as $f) {
        $l = $f['type'] . ($f['required'] && $f['type'] !== 'privacy' ? '*' : ($f['type'] === 'privacy' ? '*' : '')) . ' ' . $f['name'] . ' | ' . $f['label'];
        if ($f['options']) { $l .= ' | ' . implode(', ', $f['options']); }
        elseif ($f['placeholder'] !== '') { $l .= ' | ' . $f['placeholder']; }
        $out[] = $l;
    }
    return implode("\n", $out);
}

/* ------------------------------------------------------------------ pannello */

add_action('admin_menu', function () {
    add_menu_page('Moduli', 'Moduli', 'manage_options', 'mcdx-forms', 'mcdx_forms_page', 'dashicons-email-alt', 58);
});

function mcdx_forms_page() {
    if (!current_user_can('manage_options')) { wp_die('Non permesso'); }
    $forms = mcdx_forms_all();
    $cfg = mcdx_forms_cfg();
    $edit = isset($_GET['form']) ? sanitize_key(wp_unslash($_GET['form'])) : null;
    $new = isset($_GET['new']);
    echo '<div class="wrap"><h1 class="wp-heading-inline">Moduli</h1>';
    if (!$edit && !$new) {
        echo ' <a class="page-title-action" href="' . esc_url(admin_url('admin.php?page=mcdx-forms&new=1')) . '">Nuovo modulo</a>';
    }
    echo '<hr class="wp-header-end">';
    if (isset($_GET['saved'])) {
        echo '<div class="notice notice-success"><p>Modulo salvato. Il server lo rende attivo entro un minuto'
            . (is_dir(mcdx_forms_qdir()) ? ' (e aggiorna la copia statica)' : '') . '.</p></div>';
    }
    if (isset($_GET['deleted'])) { echo '<div class="notice notice-success"><p>Modulo eliminato.</p></div>'; }
    if ($cfg['endpoint'] === '') {
        echo '<div class="notice notice-warning"><p>L\'invio non è ancora attivo su questo sito: sul server esegui <code>mcdx forms '
            . esc_html(wp_parse_url(home_url(), PHP_URL_HOST)) . ' on</code>.</p></div>';
    }
    if ($edit || $new) { mcdx_forms_editor($edit ? ($forms[$edit] ?? null) : null, $edit); echo '</div>'; return; }

    if (!$forms) {
        echo '<p>Nessun modulo. <a href="' . esc_url(admin_url('admin.php?page=mcdx-forms&new=1')) . '">Crea il primo</a>.</p></div>';
        return;
    }
    echo '<table class="widefat striped" style="max-width:60rem"><thead><tr><th>Modulo</th><th>Shortcode</th><th>Destinatari</th><th>Campi</th><th></th></tr></thead><tbody>';
    foreach ($forms as $id => $f) {
        $del = wp_nonce_url(admin_url('admin-post.php?action=mcdx_forms_delete&form=' . $id), 'mcdx_forms_delete_' . $id);
        echo '<tr><td><strong><a href="' . esc_url(admin_url('admin.php?page=mcdx-forms&form=' . $id)) . '">' . esc_html($f['title']) . '</a></strong></td>'
            . '<td><code>[mcdx_form id="' . esc_html($id) . '"]</code></td>'
            . '<td>' . esc_html(implode(', ', $f['to'])) . '</td><td>' . count($f['fields']) . '</td>'
            . '<td><a href="' . esc_url(admin_url('admin.php?page=mcdx-forms&form=' . $id)) . '">Modifica</a> | '
            . '<a href="' . esc_url($del) . '" onclick="return confirm(\'Eliminare il modulo? Le pagine che lo usano non lo mostreranno più.\')" style="color:#b32d2e">Elimina</a></td></tr>';
    }
    echo '</tbody></table>';
    echo '<p>I messaggi ricevuti arrivano per email ai destinatari; l\'archivio si consulta dal server con <code>mcdx forms '
        . esc_html($cfg['site'] ?: wp_parse_url(home_url(), PHP_URL_HOST)) . ' messages</code>.</p></div>';
}

function mcdx_forms_editor($f, $id) {
    $err = get_transient('mcdx_forms_err_' . get_current_user_id());
    if ($err) {
        delete_transient('mcdx_forms_err_' . get_current_user_id());
        echo '<div class="notice notice-error"><p>' . implode('<br>', array_map('esc_html', $err['errors'])) . '</p></div>';
        $f = $err['form'];
    }
    $admin = get_option('admin_email');
    $f = ($f ?: []) + [
        'id' => '', 'title' => '', 'to' => [$admin], 'subject' => 'Nuovo messaggio da {nome}', 'button' => 'Invia',
        'success' => 'Grazie, il messaggio è stato inviato. Ti risponderemo al più presto.', 'redirect' => '', 'copy' => 'no',
        'fields' => null,
    ];
    $src = isset($f['source']) ? $f['source'] : ($f['fields'] ? mcdx_forms_source($f['fields']) : mcdx_forms_example());
    echo '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '" style="max-width:52rem">';
    wp_nonce_field('mcdx_forms_save');
    echo '<input type="hidden" name="action" value="mcdx_forms_save"><input type="hidden" name="orig" value="' . esc_attr($id ?: '') . '">';
    echo '<table class="form-table" role="presentation">';
    echo '<tr><th><label for="sf-title">Nome del modulo</label></th><td><input class="regular-text" id="sf-title" name="title" required value="' . esc_attr($f['title']) . '"></td></tr>';
    echo '<tr><th><label for="sf-id">Identificativo</label></th><td>';
    if ($id) { echo '<code>' . esc_html($id) . '</code> &nbsp; shortcode: <code>[mcdx_form id="' . esc_html($id) . '"]</code><input type="hidden" name="id" value="' . esc_attr($id) . '">'; }
    else { echo '<input id="sf-id" name="id" pattern="[a-z0-9-]{2,40}" required placeholder="contatti" value="' . esc_attr($f['id']) . '"><p class="description">Lettere minuscole, numeri e trattini; non si cambia più.</p>'; }
    echo '</td></tr>';
    echo '<tr><th><label for="sf-to">Destinatari</label></th><td><input class="regular-text" id="sf-to" name="to" required value="' . esc_attr(implode(', ', $f['to'])) . '"><p class="description">Uno o più indirizzi separati da virgole.</p></td></tr>';
    echo '<tr><th><label for="sf-subject">Oggetto dell\'email</label></th><td><input class="regular-text" id="sf-subject" name="subject" value="' . esc_attr($f['subject']) . '"><p class="description">Tra graffe il valore di un campo, es. <code>{nome}</code>; <code>{sito}</code> = nome del sito.</p></td></tr>';
    echo '<tr><th><label for="sf-fields">Campi</label></th><td><textarea class="large-text code" rows="10" id="sf-fields" name="fields">' . esc_textarea($src) . '</textarea>';
    echo '<p class="description">Un campo per riga: <code>tipo nome | Etichetta | scelte o testo d\'esempio</code>; l\'asterisco dopo il tipo lo rende obbligatorio.<br>'
        . 'Tipi: <code>text</code> <code>email</code> <code>tel</code> <code>url</code> <code>number</code> <code>date</code> <code>textarea</code> '
        . '<code>select</code> <code>radio</code> <code>checkboxes</code> (scelte separate da virgole), <code>checkbox</code> (sì/no), '
        . '<code>privacy</code> (consenso obbligatorio; nell\'etichetta è ammesso un link).<br>'
        . 'Esempio: <code>select* servizio | Di cosa hai bisogno? | Preventivo, Assistenza, Altro</code></p></td></tr>';
    echo '<tr><th><label for="sf-button">Testo del pulsante</label></th><td><input id="sf-button" name="button" value="' . esc_attr($f['button']) . '"></td></tr>';
    echo '<tr><th><label for="sf-success">Messaggio dopo l\'invio</label></th><td><input class="large-text" id="sf-success" name="success" value="' . esc_attr($f['success']) . '"></td></tr>';
    echo '<tr><th><label for="sf-redirect">Pagina dopo l\'invio</label></th><td><input class="regular-text" id="sf-redirect" name="redirect" placeholder="/grazie/" value="' . esc_attr($f['redirect']) . '"><p class="description">Facoltativa: al posto del messaggio porta il visitatore a questa pagina.</p></td></tr>';
    echo '<tr><th>Copia a chi scrive</th><td><select name="copy">';
    foreach (['no' => 'No', 'checkbox' => 'Se la chiede (casella nel modulo)', 'always' => 'Sempre'] as $k => $v) {
        echo '<option value="' . esc_attr($k) . '"' . selected($f['copy'], $k, false) . '>' . esc_html($v) . '</option>';
    }
    echo '</select><p class="description">Inviata all\'indirizzo del primo campo <code>email</code>.</p></td></tr>';
    echo '</table>';
    submit_button('Salva il modulo');
    echo ' <a href="' . esc_url(admin_url('admin.php?page=mcdx-forms')) . '">Torna all\'elenco</a></form>';
}

add_action('admin_post_mcdx_forms_save', function () {
    if (!current_user_can('manage_options') || !check_admin_referer('mcdx_forms_save')) { wp_die('Non permesso'); }
    $p = wp_unslash($_POST);
    $forms = mcdx_forms_all();
    $orig = sanitize_key($p['orig'] ?? '');
    $id = $orig ?: strtolower(trim((string) ($p['id'] ?? '')));
    $errors = [];
    if (!preg_match('/^[a-z0-9-]{2,40}$/', $id)) { $errors[] = 'Identificativo non valido (2-40 caratteri: lettere minuscole, numeri, trattini).'; }
    elseif (!$orig && isset($forms[$id])) { $errors[] = "Esiste già un modulo \"{$id}\"."; }
    $to = array_values(array_filter(array_map('trim', preg_split('/[,;\s]+/', (string) ($p['to'] ?? '')))));
    foreach ($to as $e) { if (!is_email($e)) { $errors[] = "Destinatario non valido: {$e}"; } }
    if (!$to) { $errors[] = 'Serve almeno un destinatario.'; }
    if (count($to) > 5) { $errors[] = 'Massimo 5 destinatari.'; }
    list($fields, $ferr) = mcdx_forms_parse($p['fields'] ?? '');
    $errors = array_merge($errors, $ferr);
    $redirect = trim((string) ($p['redirect'] ?? ''));
    if ($redirect !== '' && !preg_match('#^(/|https?://)#', $redirect)) { $errors[] = 'La pagina dopo l\'invio deve iniziare con / o https://'; }
    $copy = in_array($p['copy'] ?? 'no', ['no', 'checkbox', 'always'], true) ? $p['copy'] : 'no';
    $has_email = false;
    foreach ($fields as $fl) { if ($fl['type'] === 'email') { $has_email = true; } }
    if ($copy !== 'no' && !$has_email) { $errors[] = 'Per la copia a chi scrive serve un campo email.'; }
    $form = [
        'id' => $id, 'title' => sanitize_text_field($p['title'] ?? '') ?: $id, 'to' => $to,
        'subject' => sanitize_text_field($p['subject'] ?? ''), 'button' => sanitize_text_field($p['button'] ?? '') ?: 'Invia',
        'success' => sanitize_text_field($p['success'] ?? '') ?: 'Messaggio inviato.', 'redirect' => esc_url_raw($redirect),
        'copy' => $copy, 'fields' => $fields,
    ];
    if ($errors) {
        $form['source'] = (string) ($p['fields'] ?? '');
        set_transient('mcdx_forms_err_' . get_current_user_id(), ['errors' => $errors, 'form' => $form], 300);
        wp_safe_redirect(admin_url('admin.php?page=mcdx-forms&' . ($orig ? 'form=' . $orig : 'new=1')));
        exit;
    }
    $forms[$id] = $form;
    update_option('mcdx_forms', $forms, false);
    mcdx_forms_touch();
    wp_safe_redirect(admin_url('admin.php?page=mcdx-forms&saved=1&form=' . $id));
    exit;
});

add_action('admin_post_mcdx_forms_delete', function () {
    $id = sanitize_key($_GET['form'] ?? '');
    if (!current_user_can('manage_options') || !check_admin_referer('mcdx_forms_delete_' . $id)) { wp_die('Non permesso'); }
    $forms = mcdx_forms_all();
    unset($forms[$id]);
    update_option('mcdx_forms', $forms, false);
    mcdx_forms_touch();
    wp_safe_redirect(admin_url('admin.php?page=mcdx-forms&deleted=1'));
    exit;
});

/* ------------------------------------------------------------------ modulo nelle pagine */

add_shortcode('mcdx_form', function ($atts) {
    static $assets = false;
    $atts = shortcode_atts(['id' => ''], $atts);
    $forms = mcdx_forms_all();
    $id = sanitize_key($atts['id']);
    $cfg = mcdx_forms_cfg();
    if (!isset($forms[$id])) {
        return current_user_can('edit_pages') ? '<p><em>Modulo "' . esc_html($id) . '" inesistente (Moduli nel pannello).</em></p>' : '';
    }
    if ($cfg['endpoint'] === '' || $cfg['site'] === '') {   // senza Turnstile (servizio su Scaleway) il modulo funziona lo stesso
        return current_user_can('edit_pages') ? '<p><em>Modulo non attivo: sul server esegui mcdx forms &lt;dominio&gt; on.</em></p>' : '';
    }
    $f = $forms[$id];
    $p = 'sf-' . $id . '-';
    $ce = isset($cfg['contact_email']) ? (string) $cfg['contact_email'] : '';
    $ct = isset($cfg['contact_tel']) ? (string) $cfg['contact_tel'] : '';
    $h = '<form class="mcdx-form" id="mcdx-form-' . esc_attr($id) . '" method="post" action="' . esc_url($cfg['endpoint']) . '"'
        . ($ce !== '' ? ' data-contact-email="' . esc_attr($ce) . '"' : '') . ($ct !== '' ? ' data-contact-tel="' . esc_attr($ct) . '"' : '') . '>';
    $h .= '<input type="hidden" name="_site" value="' . esc_attr($cfg['site']) . '"><input type="hidden" name="_form" value="' . esc_attr($id) . '">';
    $T = mcdx_forms_t();
    $h .= '<div class="sf-hp" aria-hidden="true"><label>' . esc_html($T['hp']) . '<input type="text" name="_hp" tabindex="-1" autocomplete="off"></label></div>';
    foreach ($f['fields'] as $fl) {
        $n = $fl['name']; $fid = $p . $n; $req = $fl['required'] ? ' required' : '';
        $star = $fl['required'] && $fl['type'] !== 'privacy' ? ' <span class="sf-req" aria-hidden="true">*</span>' : '';
        $desc = ' aria-describedby="' . esc_attr($fid) . '-err"';
        $err = '<span class="sf-err" id="' . esc_attr($fid) . '-err"></span>';
        $ph = $fl['placeholder'] !== '' ? ' placeholder="' . esc_attr($fl['placeholder']) . '"' : '';
        $h .= '<div class="sf-field sf-' . esc_attr($fl['type']) . '" data-name="' . esc_attr($n) . '">';
        switch ($fl['type']) {
            case 'textarea':
                $h .= '<label for="' . esc_attr($fid) . '">' . $fl['label'] . $star . '</label><textarea id="' . esc_attr($fid) . '" name="' . esc_attr($n) . '" rows="6" maxlength="5000"' . $req . $ph . $desc . '></textarea>';
                break;
            case 'select':
                $h .= '<label for="' . esc_attr($fid) . '">' . $fl['label'] . $star . '</label><select id="' . esc_attr($fid) . '" name="' . esc_attr($n) . '"' . $req . $desc . '><option value="">—</option>';
                foreach ($fl['options'] as $o) { $h .= '<option>' . esc_html($o) . '</option>'; }
                $h .= '</select>';
                break;
            case 'radio':
            case 'checkboxes':
                $t = $fl['type'] === 'radio' ? 'radio' : 'checkbox';
                $h .= '<fieldset' . $desc . '><legend>' . $fl['label'] . $star . '</legend>';
                foreach ($fl['options'] as $k => $o) {
                    $h .= '<label class="sf-opt"><input type="' . $t . '" name="' . esc_attr($n) . '" value="' . esc_attr($o) . '"' . ($t === 'radio' ? $req : '') . '> ' . esc_html($o) . '</label>';
                }
                $h .= '</fieldset>';
                break;
            case 'checkbox':
            case 'privacy':
                $h .= '<label class="sf-opt"><input type="checkbox" id="' . esc_attr($fid) . '" name="' . esc_attr($n) . '" value="1"' . $req . $desc . '> ' . $fl['label'] . $star . '</label>';
                break;
            default:
                $type = $fl['type'];
                $extra = $type === 'email' ? ' autocomplete="email"' : ($type === 'tel' ? ' autocomplete="tel"' : ($n === 'nome' ? ' autocomplete="name"' : ''));
                $h .= '<label for="' . esc_attr($fid) . '">' . $fl['label'] . $star . '</label><input type="' . esc_attr($type) . '" id="' . esc_attr($fid) . '" name="' . esc_attr($n) . '" maxlength="300"' . $req . $ph . $extra . $desc . '>';
        }
        $h .= $err . '</div>';
    }
    if ($f['copy'] === 'checkbox') {
        $h .= '<div class="sf-field sf-checkbox"><label class="sf-opt"><input type="checkbox" name="_copy" value="1"> ' . esc_html($T['copy']) . '</label></div>';
    }
    if ($cfg['sitekey'] !== '') {
        $h .= '<div class="cf-turnstile" data-sitekey="' . esc_attr($cfg['sitekey']) . '" data-language="' . esc_attr($T['lang']) . '" data-size="flexible"></div>';
    }
    $h .= '<p class="sf-actions"><button type="submit" class="button wp-element-button">' . esc_html($f['button']) . '</button></p>';
    $h .= '<div class="sf-msg" role="status" aria-live="polite"></div></form>';
    $h = str_replace(["\r", "\n"], '', $h);
    if (!$assets) {
        $assets = true;
        $h .= mcdx_forms_assets($cfg['sitekey'] !== '');
    }
    return $h;
});

function mcdx_forms_assets($turnstile) {
    $css = '.mcdx-form{max-width:40rem;white-space:normal}pre>code>.mcdx-form,pre>.mcdx-form,code>.mcdx-form{font-family:system-ui,sans-serif;display:block}.mcdx-form .sf-field{margin:0 0 1rem}.mcdx-form label{display:block;margin:0 0 .25rem}'
        . '.mcdx-form .sf-opt{display:block;font-weight:normal}.mcdx-form input[type=text],.mcdx-form input[type=email],.mcdx-form input[type=tel],'
        . '.mcdx-form input[type=url],.mcdx-form input[type=number],.mcdx-form input[type=date],.mcdx-form select,.mcdx-form textarea{width:100%;box-sizing:border-box}'
        . '.mcdx-form fieldset{border:0;margin:0;padding:0}.mcdx-form legend{padding:0;margin:0 0 .25rem}'
        . '.mcdx-form .sf-req{color:#b00020}.mcdx-form .sf-err{display:block;color:#b00020;font-size:.9em}'
        . '.mcdx-form .sf-hp{position:absolute!important;left:-9999px;width:1px;height:1px;overflow:hidden}'
        . '.mcdx-form [aria-invalid=true]{border-color:#b00020}.mcdx-form .sf-msg{margin-top:.5rem}'
        . '.mcdx-form .sf-msg.ok{color:#1b5e20;font-weight:600}.mcdx-form .sf-msg.ko{color:#b00020}'
        . '.mcdx-form.sf-done .sf-field,.mcdx-form.sf-done .sf-actions,.mcdx-form.sf-done .cf-turnstile{display:none}'
        . '.mcdx-form .sf-actions button{cursor:pointer;padding:.65em 1.6em;border:1px solid currentColor;border-radius:4px;background:transparent;color:inherit;font:inherit;line-height:1.2}'
        . '.mcdx-form .sf-actions button:hover{opacity:.8}.mcdx-form .sf-actions button[disabled]{opacity:.6;cursor:default}'
        . '.mcdx-form .sf-msg a{text-decoration:underline}';
    $js = <<<'JS'
(function(){
  var T=window.mcdxFormsT||{};
  function msg(f,t,ok){var m=f.querySelector('.sf-msg');m.textContent=t;m.className='sf-msg '+(ok?'ok':'ko');}
  // server non raggiungibile: si propone di scrivere (testo già pronto) o di chiamare
  function fallback(f){
    var em=f.getAttribute('data-contact-email'),tel=f.getAttribute('data-contact-tel'),m=f.querySelector('.sf-msg');
    if(!em&&!tel){msg(f,T.offline,false);return;}
    var lines=[],fd=new FormData(f);
    fd.forEach(function(v,n){
      if(n.charAt(0)==='_'||n==='cf-turnstile-response'||typeof v!=='string'||v==='')return;
      var w=f.querySelector('.sf-field[data-name="'+n+'"]'),l=w&&w.querySelector('label,legend');
      lines.push((l?l.textContent.replace(/\s*\*\s*$/,'').trim():n)+': '+(v==='1'?T.yes:v));
    });
    m.className='sf-msg ko';m.textContent=T.down;
    if(em){var a=document.createElement('a');a.href='mailto:'+em+'?subject='+encodeURIComponent(T.subject+location.hostname)+'&body='+encodeURIComponent(lines.join('\n'));
      a.textContent=T.write+em;m.appendChild(a);}
    if(em&&tel)m.appendChild(document.createTextNode(T.or));
    if(tel){var t=document.createElement('a');t.href='tel:'+tel.replace(/[^\d+]/g,'');t.textContent=T.call+tel;m.appendChild(t);}
    m.appendChild(document.createTextNode('.'));
  }
  function clear(f){[].forEach.call(f.querySelectorAll('.sf-err'),function(e){e.textContent='';});
    [].forEach.call(f.querySelectorAll('[aria-invalid]'),function(e){e.removeAttribute('aria-invalid');});}
  document.addEventListener('submit',function(e){
    var f=e.target;
    if(!f.classList||!f.classList.contains('mcdx-form')||!window.fetch||!window.FormData)return;
    e.preventDefault();
    var b=f.querySelector('button[type=submit]'),label=b.textContent;
    clear(f);b.disabled=true;b.textContent=T.sending;msg(f,'',true);
    var ctl=window.AbortController?new AbortController():null;if(ctl)setTimeout(function(){ctl.abort();},15000);
    fetch(f.getAttribute('action'),{method:'POST',body:new FormData(f),headers:{'Accept':'application/json'},signal:ctl?ctl.signal:undefined})
      .then(function(r){if(r.status>=500||!/json/.test(r.headers.get('content-type')||''))throw new Error('server');return r.json();})
      .then(function(d){
        if(d.ok){
          if(d.redirect){location.href=d.redirect;return;}
          var r=f.getAttribute('data-redirect');if(r){location.href=r;return;}
          f.reset();f.classList.add('sf-done');msg(f,d.message,true);return;
        }
        msg(f,d.message||T.failed,false);
        var first=null;
        Object.keys(d.errors||{}).forEach(function(n){
          var w=f.querySelector('.sf-field[data-name="'+n+'"]');if(!w)return;
          w.querySelector('.sf-err').textContent=d.errors[n];
          var i=w.querySelector('input,select,textarea');if(i){i.setAttribute('aria-invalid','true');first=first||i;}
        });
        if(first)first.focus();
      })
      .catch(function(){fallback(f);})
      .then(function(){b.disabled=false;b.textContent=label;if(window.turnstile&&f.querySelector('.cf-turnstile')){try{turnstile.reset(f.querySelector('.cf-turnstile'));}catch(x){}}});
  });
})();
JS;
    $out = '<style>' . $css . '</style><script>window.mcdxFormsT=' . wp_json_encode(mcdx_forms_t()) . ';' . $js . '</script>';
    if ($turnstile) { $out .= '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>'; }
    return $out;
}

// pagina dopo l'invio: la usa anche lo script (senza aspettare il redirect del servizio)
add_filter('do_shortcode_tag', function ($out, $tag, $atts) {
    if ($tag !== 'mcdx_form' || strpos($out, '<form') !== 0) { return $out; }
    $forms = mcdx_forms_all();
    $id = sanitize_key($atts['id'] ?? '');
    if (!empty($forms[$id]['redirect'])) {
        $out = preg_replace('/^<form /', '<form data-redirect="' . esc_attr($forms[$id]['redirect']) . '" ', $out, 1);
    }
    return $out;
}, 10, 3);

// conteggio delle interazioni (clic su telefono, WhatsApp, email): attivato da "mcdx stats <dominio> on"
add_action('wp_footer', function () {
    $cfg = mcdx_forms_cfg();
    if (empty($cfg['hits']) || $cfg['endpoint'] === '' || $cfg['site'] === '') { return; }
    $src = $cfg['endpoint'] . (strpos($cfg['endpoint'], '?') === false ? '?js' : '&js');
    echo '<script defer src="' . esc_url($src) . '" data-site="' . esc_attr($cfg['site']) . '"></script>' . "\n";
});

register_activation_hook(__FILE__, 'mcdx_forms_touch');
