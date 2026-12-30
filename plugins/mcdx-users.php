<?php
/**
 * Plugin Name: MCDX Users
 * Description: Utenti bloccati: si creano, modificano ed eliminano solo da mcdx o dal pannello MCDX. Gestito da mcdx.
 * Version: 1.0
 * License: MIT
 *
 * L'elenco degli utenti approvati sta fuori dalla cartella pubblica (../.mcdx-utenti/approvati.json), di proprietà
 * di root: il sito lo legge ma non lo può cambiare. Chi non è nell'elenco (per esempio un amministratore scritto
 * direttamente nel database) non entra; chi è nell'elenco entra solo con email, ruolo e permessi approvati.
 * I clienti di WooCommerce (ruolo customer, nessun permesso oltre alla lettura) restano liberi, se il negozio li usa.
 * WP-CLI (cioè mcdx e il pannello) non ha limiti.
 */
if (!defined('ABSPATH')) exit;

function mcdx_users_cli() { return defined('WP_CLI') && WP_CLI; }

/** Elenco approvato; null se manca o non è affidabile (allora non entra nessuno). */
function mcdx_users_list() {
    static $l = false;
    if ($l !== false) return $l;
    $l = null;
    $dir = dirname(rtrim(ABSPATH, '/')) . '/.mcdx-utenti';
    $f = $dir . '/approvati.json';
    clearstatcache();
    if (!is_file($f) || @fileowner($f) !== 0 || @fileowner($dir) !== 0) return $l;   // solo un elenco scritto da root
    $j = json_decode((string) @file_get_contents($f), true);
    if (is_array($j) && isset($j['users']) && is_array($j['users'])) $l = $j;
    return $l;
}

function mcdx_users_caps($u) {
    $c = [];
    foreach ((array) $u->allcaps as $k => $v) if ($v) $c[] = (string) $k;
    sort($c);
    return $c;
}

/** Fotografia degli utenti attuali (la usa mcdx per scrivere l'elenco approvato). */
function mcdx_users_snapshot() {
    $out = [];
    foreach (get_users(['blog_id' => get_current_blog_id(), 'fields' => 'all']) as $u) {
        if (!array_diff($u->roles, ['customer']) && !array_diff(mcdx_users_caps($u), ['read', 'level_0', 'customer'])) continue;   // clienti
        $out[(string) $u->ID] = ['login' => $u->user_login, 'email' => strtolower($u->user_email), 'roles' => array_values($u->roles),
            'admin' => user_can($u, 'manage_options'), 'caps' => mcdx_users_caps($u)];
    }
    return $out;
}

/** Motivo per cui l'utente non è ammesso, '' se va bene. */
function mcdx_users_problem($u) {
    if (!$u || !$u->ID) return '';
    $l = mcdx_users_list();
    if (!$l) return 'elenco degli utenti approvati mancante o non valido (mcdx wp-users <dominio> approve)';
    $caps = mcdx_users_caps($u);
    $a = $l['users'][(string) $u->ID] ?? null;
    if ($a) {
        if ($a['login'] !== $u->user_login) return 'nome utente cambiato';
        if (strtolower($a['email']) !== strtolower($u->user_email)) return 'email cambiata';
        $r1 = $a['roles']; $r2 = array_values($u->roles); sort($r1); sort($r2);
        if ($r1 !== $r2) return 'ruolo cambiato';
        if (empty($a['admin']) && array_diff($caps, $a['caps'])) return 'permessi in più: ' . implode(', ', array_diff($caps, $a['caps']));
        return '';
    }
    if (!empty($l['customers']) && !array_diff($u->roles, ['customer']) && !array_diff($caps, ['read', 'level_0', 'customer'])) return '';
    return 'utente non approvato';
}

function mcdx_users_log($u, $perche) {
    error_log(sprintf('mcdx-users: bloccato %s (ID %d, %s): %s', $u->user_login, $u->ID, $u->user_email, $perche));
}

if (mcdx_users_cli()) return;   // mcdx e il pannello: nessun limite (le funzioni sopra restano per mcdx)

// --------------------------------------------------------------- chi entra
add_filter('determine_current_user', function ($id) {
    if (!$id) return $id;
    $u = get_userdata($id);
    if ($u && ($p = mcdx_users_problem($u))) { mcdx_users_log($u, $p); return 0; }
    return $id;
}, PHP_INT_MAX);

add_action('set_current_user', function () {   // anche chi entra per altre strade (login unico, plugin)
    $u = wp_get_current_user();
    if ($u->ID && ($p = mcdx_users_problem($u))) { mcdx_users_log($u, $p); wp_clear_auth_cookie(); wp_set_current_user(0); }
}, PHP_INT_MAX);

add_filter('authenticate', function ($u) {
    if ($u instanceof WP_User && ($p = mcdx_users_problem($u))) {
        mcdx_users_log($u, $p);
        return new WP_Error('mcdx_users', 'Accesso non consentito: gli utenti di questo sito si gestiscono dal pannello MCDX.');
    }
    return $u;
}, 99);

add_filter('wp_is_application_passwords_available', '__return_false');   // niente accessi alla REST API che saltano Authelia

// --------------------------------------------------------------- niente modifiche dal sito
add_filter('map_meta_cap', function ($caps, $cap, $user_id, $args) {
    if (in_array($cap, ['create_users', 'add_users', 'delete_users', 'delete_user', 'remove_users', 'remove_user',
                        'promote_users', 'promote_user', 'edit_users'], true)) return ['do_not_allow'];
    if ($cap === 'edit_user' && (int) ($args[0] ?? 0) !== (int) $user_id) return ['do_not_allow'];   // solo il proprio profilo
    return $caps;
}, PHP_INT_MAX, 4);

add_filter('pre_option_users_can_register', fn() => 0);
add_filter('pre_option_default_role', fn() => !empty(mcdx_users_list()['customers']) ? 'customer' : 'subscriber');

// utenti nuovi creati dal sito: restano solo i clienti del negozio
add_action('user_register', function ($id) {
    $u = get_userdata($id);
    if (!$u || !($p = mcdx_users_problem($u))) return;
    mcdx_users_log($u, 'creato dal sito, eliminato');
    require_once ABSPATH . 'wp-admin/includes/user.php';
    wp_delete_user($id);
    wp_die('Gli utenti di questo sito si creano dal pannello MCDX.', '', ['response' => 403]);
}, PHP_INT_MAX);

// il proprio profilo: email e nome utente restano quelli approvati (l'email collega l'utente ad Authelia)
add_filter('wp_pre_insert_user_data', function ($data, $update, $id) {
    if (!$update || !$id) return $data;
    $a = mcdx_users_list()['users'][(string) $id] ?? null;
    if ($a) { $data['user_email'] = $a['email']; $data['user_login'] = $a['login']; }
    return $data;
}, PHP_INT_MAX, 3);

// ruoli e permessi cambiati dal sito: si torna a quelli approvati (o a nessun ruolo)
$mcdx_users_meta = function ($mid, $id, $key) {
    global $wpdb;
    if ($key !== $wpdb->get_blog_prefix() . 'capabilities') return;
    $u = new WP_User($id);
    if (!($p = mcdx_users_problem($u))) return;
    $a = mcdx_users_list()['users'][(string) $id] ?? null;
    $c = $a ? array_fill_keys($a['roles'], true) : (!empty(mcdx_users_list()['customers']) ? ['customer' => true] : []);
    $wpdb->update($wpdb->usermeta, ['meta_value' => maybe_serialize($c)], ['user_id' => $id, 'meta_key' => $key]);
    wp_cache_delete($id, 'user_meta');
    mcdx_users_log($u, $p . ' dal sito, ripristinato');
};
add_action('added_user_meta', $mcdx_users_meta, PHP_INT_MAX, 3);
add_action('updated_user_meta', $mcdx_users_meta, PHP_INT_MAX, 3);

add_action('delete_user', function ($id) {
    if (isset(mcdx_users_list()['users'][(string) $id])) wp_die('Gli utenti di questo sito si eliminano dal pannello MCDX.', '', ['response' => 403]);
});

// avviso nella pagina Utenti
add_action('admin_notices', function () {
    $s = function_exists('get_current_screen') ? get_current_screen() : null;
    if ($s && in_array($s->id, ['users', 'profile', 'user-edit'], true))
        echo '<div class="notice notice-info"><p>Gli utenti di questo sito si aggiungono, modificano ed eliminano dal pannello MCDX.</p></div>';
});
