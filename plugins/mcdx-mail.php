<?php
/**
 * Plugin Name: MCDX Mail
 * Description: Le email di WordPress (moduli, recupero password, notifiche) escono dall'SMTP del server configurato con mcdx. Gestito da mcdx.
 * Version: 1.0
 * License: MIT
 *
 * WordPress consegna al servizio di posta locale del server (127.0.0.1:25, solo dall'interno), che le inoltra al
 * fornitore SMTP scelto con «mcdx email smtp». Le credenziali restano al server: né WordPress né il database le vedono.
 * Il mittente diventa quello verificato presso il fornitore (o quello del sito, se indicato); chi ha scritto (es. il visitatore di un modulo)
 * resta come «Rispondi a», così una risposta torna a lui.
 */
if (!defined('ABSPATH')) exit;

add_action('phpmailer_init', function ($m) {
    $orig = $m->From;
    $name = $m->FromName;
    // mittente proprio del sito (mcdx email wordpress from): dominio verificato presso il fornitore
    if (defined('MCDX_MAIL_FROM') && MCDX_MAIL_FROM) {
        $m->From = MCDX_MAIL_FROM;
        $m->Sender = MCDX_MAIL_FROM;
    }
    $m->isSMTP();
    $m->Host = '127.0.0.1';
    $m->Port = 25;
    $m->SMTPAuth = false;
    $m->SMTPSecure = '';
    $m->SMTPAutoTLS = false;
    // il mittente vero lo imposta il servizio locale (indirizzo verificato); qui il nome resta quello del sito
    if ($name === '' || $name === 'WordPress') {
        $m->FromName = wp_specialchars_decode(get_bloginfo('name'), ENT_QUOTES);
    }
    // chi ha scritto diventa «Rispondi a», se il modulo non l'ha già indicato
    if ($orig && stripos($orig, 'wordpress@') !== 0 && strcasecmp($orig, $m->From) !== 0 && !$m->getReplyToAddresses()) {
        $m->addReplyTo($orig, $name === 'WordPress' ? '' : $name);
    }
}, 99);
