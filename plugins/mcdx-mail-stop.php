<?php
/**
 * Plugin Name: MCDX Mail Stop
 * Description: Nessuna email parte da questo WordPress: ordini, registrazioni, reset password e moduli restano qui, in Strumenti → Email bloccate. Con mcdx mail-stop <dominio> on --to email tutte le email vanno a un solo indirizzo.
 * Version: 1.0
 * Author: MCDX (https://mcdx.dev)
 * License: MIT
 *
 * Lo installa mcdx (mail-stop, e da solo sulle copie di staging) in wp-content/mu-plugins/: non si disattiva dal pannello.
 * Per togliere il blocco: mcdx mail-stop <dominio> off.
 */
defined('ABSPATH') || exit;

// prima che WordPress (o WP Mail SMTP, WooCommerce…) mandi qualcosa
add_filter('pre_wp_mail', function ($null, $a) {
    if (!empty($GLOBALS['mcdx_email_devia'])) return $null;
    $a = (array) $a;
    $devia = sanitize_email(defined('MCDX_EMAIL_DEVIA') ? MCDX_EMAIL_DEVIA : '__DEVIA__');
    $a_chi = is_array($a['to'] ?? '') ? implode(', ', $a['to']) : (string) ($a['to'] ?? '');
    $log = get_option('mcdx_email_bloccate', []);
    array_unshift($log, ['quando' => current_time('mysql'), 'a' => $a_chi, 'oggetto' => (string) ($a['subject'] ?? ''), 'deviata' => $devia]);
    update_option('mcdx_email_bloccate', array_slice($log, 0, 200), false);
    if ($devia) {   // deviata: arriva solo a te, con il destinatario vero nell'oggetto
        $GLOBALS['mcdx_email_devia'] = true;   // la copia deviata passa (solo questa)
        $intest = (array) ($a['headers'] ?? []);
        $intest = array_filter(is_array($intest) ? $intest : explode("\n", (string) $intest), fn($h) => !preg_match('/^\s*(cc|bcc)\s*:/i', $h));
        try { $ok = wp_mail($devia, '[sviluppo → ' . $a_chi . '] ' . ($a['subject'] ?? ''), $a['message'] ?? '', $intest, $a['attachments'] ?? []); }
        finally { $GLOBALS['mcdx_email_devia'] = false; }
        return $ok;
    }
    return true;   // "inviata" per WordPress, ma non parte
}, 1, 2);

// per i plugin che usano PHPMailer senza wp_mail: niente server di posta
add_action('phpmailer_init', function ($m) { if (!empty($GLOBALS['mcdx_email_devia'])) return; $m->Mailer = 'mail'; $m->Host = '127.0.0.1'; $m->Port = 1; $m->ClearAllRecipients(); }, PHP_INT_MAX);

add_action('admin_menu', function () {
    add_management_page('Email bloccate', 'Email bloccate', 'manage_options', 'mcdx-email-bloccate', function () {
        $log = get_option('mcdx_email_bloccate', []);
        $d = sanitize_email(defined('MCDX_EMAIL_DEVIA') ? MCDX_EMAIL_DEVIA : '__DEVIA__');
        echo '<div class="wrap"><h1>Email bloccate</h1><p>Sito di sviluppo: le email non partono' .
            ($d ? ' e vengono deviate a <strong>' . esc_html($d) . '</strong>' : '') . '. Ultime 200:</p>';
        echo '<table class="widefat striped"><thead><tr><th>Quando</th><th>Destinatario</th><th>Oggetto</th></tr></thead><tbody>';
        foreach ($log as $r) printf('<tr><td>%s</td><td>%s</td><td>%s</td></tr>', esc_html($r['quando']), esc_html($r['a']), esc_html($r['oggetto']));
        if (!$log) echo '<tr><td colspan="3">Nessuna email finora.</td></tr>';
        echo '</tbody></table></div>';
    });
});

add_action('admin_notices', function () {
    if (current_user_can('manage_options')) echo '<div class="notice notice-warning"><p><strong>Sito di sviluppo:</strong> le email non partono. <a href="' . esc_url(admin_url('tools.php?page=mcdx-email-bloccate')) . '">Email bloccate</a></p></div>';
});
