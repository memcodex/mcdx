<?php
/**
 * MCDX Sites – amministrazione con l'identità del sito (prima versione di «mcdx-admin», dentro il tema).
 *
 *  - colori della bacheca presi dal sito (Aspetto MCDX o template): barra, menu, pulsanti
 *  - pagina di accesso con logo, colori e font del sito
 *  - «Bacheca MCDX»: stato della pubblicazione, bozze, ultime voci, pulsanti per le cose di tutti i giorni;
 *    gli amministratori trovano la bacheca di WordPress sotto «Bacheca di WordPress»
 *  - menu più corto per chi scrive (chi non amministra): niente Strumenti, «Media» diventa «Immagini»
 */
if (!defined('ABSPATH')) exit;

// MCDX Mood: l'identità dell'amministrazione (bianco e nero, Glacial Indifference), uguale per tutti i siti
const MCDX_MOOD_FONT = "'Glacial Indifference', Questrial, 'Century Gothic', system-ui, -apple-system, 'Segoe UI', sans-serif";

function mcdx_admin_tinte() {
    return ['scuro' => '#141414', 'accento' => '#141414', 'su_accento' => '#ffffff', 'titoli' => MCDX_MOOD_FONT,
            'sfondo' => '#f6f6f4', 'bordo' => '#dcdcd8', 'tenue' => '#5e5e5a', 'grigio' => '#ececea'];
}

// caratteri dell'amministrazione: Questrial (nel tema) e i font caricati in Aspetto MCDX (Glacial Indifference…)
function mcdx_admin_font_face() {
    $css = '@font-face{font-family:"Questrial";src:url("' . esc_url(get_theme_file_uri('builder/fonts/questrial.woff2')) . '") format("woff2");font-display:swap}';
    return $css . (function_exists('mcdx_font_caricati_css') ? mcdx_font_caricati_css() : '') . (function_exists('mcdx_font_libreria_css') ? mcdx_font_libreria_css() : '');
}

// ---- amministrazione in stile Mood
add_action('admin_head', function () {
    $f = MCDX_MOOD_FONT;
    echo '<style id="mcdx-mood-font">' . mcdx_admin_font_face() . '</style>';
    echo "<style id='mcdx-mood-admin'>
body.wp-admin, #wpwrap, #wpcontent, #wpfooter { background: #f6f6f4; }
body.wp-admin, .wp-admin #wpwrap, .wp-admin .wrap, .wp-admin #adminmenu, .wp-admin #wpadminbar *, .wp-admin input, .wp-admin select, .wp-admin textarea, .wp-admin .button { font-family: {$f}; }
.wp-admin .wrap h1, .wp-admin .wrap h2 { font-weight: 400; }
#wpadminbar { background: #141414; }
#wpadminbar .ab-top-menu > li:hover > .ab-item, #wpadminbar .ab-top-menu > li.hover > .ab-item, #wpadminbar .ab-top-menu > li > .ab-item:focus { background: #2a2a28; color: #fff; }
#wpadminbar .menupop .ab-sub-wrapper { background: #141414; }
#adminmenuback, #adminmenuwrap, #adminmenu { background: #fff; }
#adminmenuback { border-right: 1px solid #dcdcd8; }
#adminmenu { margin-top: 14px; }
#adminmenu > li > a.menu-top { color: #141414; margin: 1px 10px; border-radius: 6px; }
#adminmenu > li > a.menu-top .wp-menu-name { padding: 9px 8px 9px 34px; }
#adminmenu div.wp-menu-image:before { color: #5e5e5a; }
#adminmenu li.menu-top:hover > a, #adminmenu li.opensub > a.menu-top, #adminmenu li > a.menu-top:focus { background: #ececea; color: #141414; }
#adminmenu li.menu-top:hover div.wp-menu-image:before, #adminmenu li.opensub div.wp-menu-image:before { color: #141414; }
#adminmenu li.wp-has-current-submenu a.wp-has-current-submenu, #adminmenu li.current a.menu-top, #adminmenu .wp-has-current-submenu .wp-submenu .wp-submenu-head { background: #141414; color: #fff; }
#adminmenu li.wp-has-current-submenu div.wp-menu-image:before, #adminmenu li.current div.wp-menu-image:before, #adminmenu li.wp-has-current-submenu:hover div.wp-menu-image:before { color: #fff; }
#adminmenu .wp-menu-arrow, #adminmenu li.wp-has-current-submenu .wp-menu-arrow { display: none; }
ul#adminmenu a.wp-has-current-submenu:after, ul#adminmenu > li.current > a.current:after { display: none; }
.wp-admin .wrap .page-title-action { color: #141414; border: 1.5px solid #141414; border-radius: 6px; background: transparent; }
.wp-admin .wrap .page-title-action:hover { background: #141414; color: #fff; }
#adminmenu .wp-submenu, #adminmenu .wp-has-current-submenu .wp-submenu, #adminmenu .wp-has-current-submenu.opensub .wp-submenu { background: #fff; }
#adminmenu .wp-has-current-submenu .wp-submenu { padding: 4px 0 8px 10px; margin: 0; }
#adminmenu .wp-submenu a, #adminmenu .wp-has-current-submenu .wp-submenu a { color: #5e5e5a; }
#adminmenu .wp-submenu a:hover, #adminmenu .wp-submenu a:focus, #adminmenu .wp-submenu li.current a { color: #141414; }
#adminmenu .wp-submenu li.current a { font-weight: 600; }
#adminmenu .opensub .wp-submenu, #adminmenu .wp-not-current-submenu .wp-submenu { box-shadow: 0 6px 24px rgba(0,0,0,.12); border: 1px solid #dcdcd8; border-radius: 8px; }
#adminmenu .awaiting-mod, #adminmenu .update-plugins { background: #141414; color: #fff; }
#collapse-button { color: #5e5e5a; }
/* icone del menu: leggibili sul bianco (WordPress le colora per il menu scuro, anche quelle SVG) */
#adminmenu div.wp-menu-image:before, #adminmenu .wp-menu-image.dashicons-before:before { color: #5e5e5a !important; opacity: 1; }
#adminmenu li.menu-top:hover div.wp-menu-image:before, #adminmenu li.opensub div.wp-menu-image:before, #adminmenu li > a.menu-top:focus div.wp-menu-image:before { color: #141414 !important; }
#adminmenu li.wp-has-current-submenu div.wp-menu-image:before, #adminmenu li.current div.wp-menu-image:before { color: #fff !important; }
#adminmenu .wp-menu-image.svg { filter: brightness(0) opacity(.62); }
#adminmenu li.menu-top:hover .wp-menu-image.svg, #adminmenu li.opensub .wp-menu-image.svg { filter: brightness(0); }
#adminmenu li.wp-has-current-submenu .wp-menu-image.svg, #adminmenu li.current .wp-menu-image.svg { filter: brightness(0) invert(1); }
#adminmenu .wp-menu-image img { filter: grayscale(1); }
#adminmenu li.menu-top:hover, #adminmenu li.opensub, #adminmenu li.menu-top.opensub, #adminmenu li.menu-top { background: transparent; }
.folded #adminmenu li.opensub > a.menu-top, .folded #adminmenu li.menu-top:hover > a.menu-top { background: #ececea; }
#adminmenu li.wp-has-submenu.wp-not-current-submenu.opensub:hover:after, #adminmenu li.wp-has-submenu.wp-not-current-submenu:focus-within:after, #adminmenu li.wp-has-submenu.wp-not-current-submenu:hover:after { display: none; }
#adminmenu li > a.menu-top, #adminmenu li.menu-top:hover > a.menu-top, #adminmenu li.opensub > a.menu-top { box-shadow: none; border: 0; }
#adminmenu li.menu-top { border: 0; }
/* WordPress 7.2+: icone SVG nel menu, colorate dal colore del contenitore */
#adminmenu div.wp-menu-image { color: #5e5e5a !important; }
#adminmenu li.menu-top:hover div.wp-menu-image, #adminmenu li.opensub div.wp-menu-image, #adminmenu li a:focus div.wp-menu-image { color: #141414 !important; }
#adminmenu li.wp-has-current-submenu div.wp-menu-image, #adminmenu li.current div.wp-menu-image, #adminmenu a.current:hover div.wp-menu-image, #adminmenu li.wp-has-current-submenu:hover div.wp-menu-image { color: #fff !important; }
#adminmenu div.wp-menu-image.svg-icon svg { fill: currentColor; }
/* menu ridotto più largo e arioso (52 px invece di 36) */
.folded #adminmenuback, .folded #adminmenuwrap, .folded #adminmenu, .folded #adminmenu li.menu-top { width: 52px; }
.folded #wpcontent, .folded #wpfooter { margin-left: 52px; }
.folded #adminmenu > li > a.menu-top { margin: 3px 6px; height: 40px; }
.folded #adminmenu div.wp-menu-image { width: 40px; height: 40px; display: grid; place-items: center; }
.folded #adminmenu div.wp-menu-image:before { padding: 0; }
.folded #adminmenu .wp-submenu { left: 52px; }
.folded #adminmenu .wp-submenu-head { margin-left: 0; }
#adminmenu > li > a.menu-top { margin-top: 2px; margin-bottom: 2px; }
@media screen and (max-width: 960px) and (min-width: 783px) {
  .auto-fold #adminmenuback, .auto-fold #adminmenuwrap, .auto-fold #adminmenu, .auto-fold #adminmenu li.menu-top { width: 52px; }
  .auto-fold #wpcontent, .auto-fold #wpfooter { margin-left: 52px; }
  .auto-fold #adminmenu > li > a.menu-top { margin: 3px 6px; height: 40px; }
  .auto-fold #adminmenu div.wp-menu-image { width: 40px; height: 40px; display: grid; place-items: center; }
  .auto-fold #adminmenu div.wp-menu-image:before { padding: 0; }
  .auto-fold #adminmenu .wp-submenu { left: 52px; }
}
/* voce attiva: anche al passaggio del mouse resta nera */
#adminmenu li.wp-has-current-submenu a.wp-has-current-submenu:hover, #adminmenu li.current a.menu-top:hover, #adminmenu li.wp-has-current-submenu:hover a.wp-has-current-submenu { background: #141414; color: #fff; }
#adminmenu li.menu-top:hover > a.menu-top:not(.wp-has-current-submenu):not(.current) { background: #ececea; color: #141414; }
/* menu ridotto e pulsante «Riduci menu» */
#collapse-button:hover, #collapse-button:focus { background: #ececea; color: #141414; box-shadow: none; }
#collapse-button:hover .collapse-button-icon:after, #collapse-button:focus .collapse-button-icon:after { color: #141414; }
#collapse-button .collapse-button-icon:after { color: #5e5e5a; }
.folded #adminmenu li.wp-has-current-submenu .wp-submenu, .folded #adminmenu .wp-submenu { padding: 6px 0; margin: 0; border-radius: 8px; }
.folded #adminmenu .wp-submenu .wp-submenu-head { background: #141414; color: #fff; border-radius: 8px 8px 0 0; }
/* sottomenu (aperto e a comparsa): WordPress 7 usa colori chiari per il menu scuro, qui servono scuri */
#adminmenu .wp-submenu, #adminmenu .wp-has-current-submenu .wp-submenu, #adminmenu .wp-has-current-submenu.opensub .wp-submenu, #adminmenu a.wp-has-current-submenu:focus + .wp-submenu { background: #fff !important; }
#adminmenu .wp-submenu a, #adminmenu .wp-has-current-submenu .wp-submenu a, #adminmenu .wp-has-current-submenu.opensub .wp-submenu a, #adminmenu a.wp-has-current-submenu:focus + .wp-submenu a { color: #5e5e5a !important; }
#adminmenu .wp-submenu a:hover, #adminmenu .wp-submenu a:focus, #adminmenu .wp-submenu li.current a, #adminmenu .wp-has-current-submenu .wp-submenu li.current a, #adminmenu .wp-has-current-submenu.opensub .wp-submenu li.current a { color: #141414 !important; }
#adminmenu .wp-submenu .wp-submenu-head, #adminmenu li.wp-has-current-submenu .wp-submenu .wp-submenu-head, .folded #adminmenu .wp-submenu .wp-submenu-head { background: #141414 !important; color: #fff !important; }
#adminmenu li.current a.menu-top, #adminmenu li.wp-has-current-submenu a.wp-has-current-submenu, .folded #adminmenu li.current.menu-top { background: #141414 !important; color: #fff !important; }
/* sottomenu a comparsa */
#adminmenu .wp-submenu a:focus, #adminmenu .wp-submenu a:hover { background: transparent; color: #141414; text-decoration: underline; }
/* fuoco con la tastiera e link nelle tabelle */
.wp-admin a:focus, .wp-core-ui .button:focus, .wp-admin input[type=checkbox]:focus, .wp-admin input[type=radio]:focus { box-shadow: 0 0 0 2px #141414; outline: 2px solid transparent; }
.wp-admin input[type=checkbox]:checked::before { filter: brightness(0); }
.wp-list-table .row-actions a:hover, .wp-list-table a.row-title:hover, .subsubsub a:hover, .subsubsub a.current { color: #141414; }
.wp-list-table tr:hover { background: #fafaf8; }
.wp-core-ui .button-link, .row-actions .button-link { color: #141414; } .wp-core-ui .button-link:hover { color: #5e5e5a; }
.row-actions .trash a, .row-actions .delete a, .submitdelete { color: #b32d2e; }
#wpadminbar .ab-submenu .ab-item:hover, #wpadminbar .ab-submenu a:focus { color: #fff; background: #2a2a28; }
#wpadminbar .quicklinks .menupop ul li a:hover, #wpadminbar .quicklinks .menupop ul li a:focus { color: #fff; }
#wpadminbar .ab-top-menu > li:hover > .ab-item .ab-icon:before, #wpadminbar li:hover .ab-item:before { color: #fff; }
.wp-core-ui .notice.is-dismissible .notice-dismiss:hover:before { color: #141414; }
.wp-core-ui .button-primary { background: #141414; border-color: #141414; color: #fff; border-radius: 6px; }
.wp-core-ui .button-primary:hover, .wp-core-ui .button-primary:focus { background: #3a3a37; border-color: #3a3a37; color: #fff; }
.wp-core-ui .button, .wp-core-ui .button-secondary { color: #141414; border-color: #141414; border-radius: 6px; background: transparent; }
.wp-core-ui .button:hover, .wp-core-ui .button-secondary:hover { background: #ececea; color: #141414; border-color: #141414; }
body.wp-admin a, body.wp-admin .wrap a, body.wp-admin .notice a { color: #141414; } body.wp-admin a:hover, body.wp-admin a:active { color: #5e5e5a; }
.wp-admin .postbox, .wp-admin .card, .wp-list-table { border-color: #dcdcd8; }
.wp-admin input[type=text], .wp-admin input[type=email], .wp-admin input[type=search], .wp-admin input[type=password], .wp-admin input[type=url], .wp-admin select, .wp-admin textarea { border-color: #c9c9c4; border-radius: 6px; }
.wp-admin input:focus, .wp-admin select:focus, .wp-admin textarea:focus { border-color: #141414; box-shadow: 0 0 0 1px #141414; }
</style>";
});

// ---- pagina di accesso
add_action('login_enqueue_scripts', function () {
    $t = mcdx_admin_tinte();
    $logo = function_exists('mcdx_logo_id') ? mcdx_logo_id() : 0;
    $img = $logo ? wp_get_attachment_image_url($logo, 'medium') : '';
    $f = MCDX_MOOD_FONT;
    echo '<style id="mcdx-mood-font">' . mcdx_admin_font_face() . '</style>';
    echo '<style id="mcdx-login">
body.login { background: #f6f6f4; }
.login #login h1 a { ' . ($img ? 'background-image: url(' . esc_url($img) . ') !important; background-size: contain !important; background-position: center; width: 100%; height: 90px;'
                         : 'background-image: none !important; width: auto; height: auto; text-indent: 0; overflow: visible; font: 400 30px/1.2 ' . esc_attr($f) . '; color: ' . esc_attr($t['scuro']) . '; text-decoration: none;') . ' }
.login form { border: 1px solid #dcdcd8; border-radius: 12px; box-shadow: none; }
body.login, .login input, .login label, .login .button { font-family: ' . $f . '; }
.login input[type=text], .login input[type=password] { border-radius: 6px; border-color: #c9c9c4; }
.login.wp-core-ui .button-primary { background: ' . esc_attr($t['accento']) . '; border-color: ' . esc_attr($t['accento']) . '; color: ' . esc_attr($t['su_accento']) . '; }
.login #nav a, .login #backtoblog a { color: ' . esc_attr($t['scuro']) . '; }
</style>';
});
add_filter('login_headerurl', function () { return home_url('/'); });
add_filter('login_headertext', function () { return get_bloginfo('name'); });

// ---- Bacheca MCDX
function mcdx_admin_tipo() {
    return (defined('MCDX_TIPO') && MCDX_TIPO && post_type_exists(MCDX_TIPO)) ? MCDX_TIPO : 'post';
}

add_action('admin_menu', function () {
    remove_menu_page('index.php');
    add_menu_page('Bacheca', 'Bacheca', 'read', 'mcdx-bacheca', 'mcdx_admin_bacheca', 'dashicons-admin-home', 1);
    add_submenu_page('mcdx-bacheca', 'Bacheca', 'Bacheca', 'read', 'mcdx-bacheca', 'mcdx_admin_bacheca');
    add_submenu_page('mcdx-bacheca', 'Guida', 'Guida', 'edit_posts', 'mcdx-guida', 'mcdx_admin_guida');
    if (current_user_can('manage_options')) add_submenu_page('mcdx-bacheca', 'Bacheca di WordPress', 'Bacheca di WordPress', 'manage_options', 'index.php?wp=1');
    // con un tipo di contenuto proprio (Recensioni…) gli Articoli vuoti non servono
    if (mcdx_admin_tipo() !== 'post' && !wp_count_posts('post')->publish && !wp_count_posts('post')->draft) remove_menu_page('edit.php');
    if (!current_user_can('manage_options')) {
        remove_menu_page('tools.php');
        global $menu;
        foreach ((array) $menu as $i => $m) if (($m[2] ?? '') === 'upload.php') $menu[$i][0] = 'Immagini';
    }
}, 999);

// chi entra arriva alla Bacheca MCDX; la bacheca di WordPress resta con ?wp=1
add_action('load-index.php', function () {
    if (empty($_GET['wp'])) { wp_safe_redirect(admin_url('admin.php?page=mcdx-bacheca')); exit; }
});

// stato dei backup: lo scrive mcdx (mcdx backup run) nella cartella di scambio del sito
function mcdx_admin_backup() {
    $f = dirname(rtrim(ABSPATH, '/')) . '/tmp/mcdx/backup-status.json';
    $d = is_readable($f) ? json_decode((string) file_get_contents($f), true) : null;
    return is_array($d) && !empty($d['ts']) ? $d : null;
}

// richieste di assistenza: una email a chi segue il sito (indirizzo in Bacheca, solo per gli amministratori)
function mcdx_admin_assistenza() {
    $e = get_option('mcdx_assistenza', '');
    return is_email($e) ? $e : '';
}
add_action('admin_post_mcdx_assistenza_imposta', function () {
    if (!current_user_can('manage_options')) wp_die('Permesso negato.');
    check_admin_referer('mcdx-assistenza-imposta');
    $e = sanitize_email(wp_unslash($_POST['email'] ?? ''));
    update_option('mcdx_assistenza', is_email($e) ? $e : '', false);
    wp_safe_redirect(admin_url('admin.php?page=mcdx-bacheca&fatto=indirizzo')); exit;
});
add_action('admin_post_mcdx_assistenza', function () {
    if (!current_user_can('edit_posts')) wp_die('Permesso negato.');
    check_admin_referer('mcdx-assistenza');
    $a = mcdx_admin_assistenza();
    $ogg = sanitize_text_field(wp_unslash($_POST['oggetto'] ?? ''));
    $msg = sanitize_textarea_field(wp_unslash($_POST['messaggio'] ?? ''));
    if (!$a || $msg === '') { wp_safe_redirect(admin_url('admin.php?page=mcdx-bacheca&fatto=vuota')); exit; }
    $u = wp_get_current_user();
    $sito = get_bloginfo('name');
    $corpo = $msg . "\n\n--\nDa: " . $u->display_name . ' <' . $u->user_email . ">\nSito: " . $sito . ' – ' . home_url('/') . "\nInviata dalla Bacheca il " . date_i18n('j F Y, H:i');
    $ok = wp_mail($a, '[' . $sito . '] ' . ($ogg ?: 'Richiesta di assistenza'), $corpo, ['Reply-To: ' . $u->display_name . ' <' . $u->user_email . '>']);
    wp_safe_redirect(admin_url('admin.php?page=mcdx-bacheca&fatto=' . ($ok ? 'inviata' : 'errore'))); exit;
});

function mcdx_admin_bacheca() {
    $u = wp_get_current_user();
    $nome = $u->first_name ?: $u->display_name;
    $ora = (int) current_time('G');
    $saluto = $ora < 13 ? 'Buongiorno' : ($ora < 18 ? 'Buon pomeriggio' : 'Buonasera');
    $tipo = mcdx_admin_tipo();
    $og = get_post_type_object($tipo);
    $t = mcdx_admin_tinte();
    $bozze = (int) (wp_count_posts($tipo)->draft ?? 0) + (int) (wp_count_posts('page')->draft ?? 0);
    $commenti = current_user_can('moderate_comments') ? (int) wp_count_comments()->moderated : 0;

    $pubblicazione = null;
    if (function_exists('mcdx_static_status')) {
        list($st, $dirty, $req) = mcdx_static_status();
        $ts = (int) ($st['ts'] ?? 0);
        if ($req || ($st['stato'] ?? '') === 'in corso') $pubblicazione = ['in corso…', 'La copia pubblica si sta aggiornando.', '#a8620a'];
        elseif ($dirty > $ts) $pubblicazione = ['modifiche da pubblicare', 'Partono da sole tra qualche minuto, oppure «Pubblica ora».', '#a8620a'];
        elseif (($st['stato'] ?? '') && $st['stato'] !== 'ok') $pubblicazione = [$st['stato'], $st['messaggio'] ?? '', '#b32d2e'];
        elseif ($ts) $pubblicazione = [date_i18n('j F, H:i', $ts + (int) (get_option('gmt_offset') * HOUR_IN_SECONDS)), 'Copia pubblica aggiornata.', '#1f7a4d'];
        else $pubblicazione = ['non ancora', 'Il sito pubblico non è ancora stato generato.', '#a8620a'];
    }
    $ultime = get_posts(['post_type' => $tipo, 'post_status' => ['publish', 'draft', 'pending', 'future'], 'numberposts' => 6, 'orderby' => 'modified']);
    $stati = ['publish' => ['Pubblicata', '#1f7a4d'], 'draft' => ['Bozza', '#a8620a'], 'pending' => ['In revisione', '#a8620a'], 'future' => ['Programmata', '#2271b1']];
    $a = esc_attr($t['accento']); $sa = esc_attr($t['su_accento']); $s = esc_attr($t['scuro']);
    ?>
<div class="wrap mcdx-bacheca">
  <div class="mcdx-b-testa">
    <div>
      <h1><?php echo esc_html($saluto . ', ' . $nome); ?></h1>
      <p><?php echo esc_html(get_bloginfo('name')); ?> · <a href="<?php echo esc_url(home_url('/')); ?>" target="_blank">apri il sito ↗</a></p>
    </div>
    <div class="mcdx-b-azioni">
      <?php if (current_user_can($og->cap->create_posts)): ?>
        <a class="mcdx-b-pieno" href="<?php echo esc_url(admin_url('post-new.php' . ($tipo === 'post' ? '' : '?post_type=' . $tipo))); ?>">+ <?php echo esc_html($og->labels->add_new_item); ?></a>
      <?php endif; ?>
      <?php if ($pubblicazione && current_user_can('edit_pages')): ?>
        <a class="mcdx-b-vuoto" href="<?php echo esc_url(wp_nonce_url(admin_url('admin-post.php?action=mcdx_static_publish'), 'mcdx_static')); ?>">Pubblica ora</a>
      <?php endif; ?>
    </div>
  </div>

  <div class="mcdx-b-schede">
    <?php if ($pubblicazione): ?>
    <div class="mcdx-b-scheda"><span>Ultima pubblicazione</span><strong><?php echo esc_html($pubblicazione[0]); ?></strong>
      <small style="color:<?php echo esc_attr($pubblicazione[2]); ?>">● <?php echo esc_html($pubblicazione[1]); ?></small></div>
    <?php endif; ?>
    <div class="mcdx-b-scheda"><span>Bozze</span><strong><?php echo $bozze; ?></strong>
      <small><a href="<?php echo esc_url(admin_url('edit.php?post_status=draft' . ($tipo === 'post' ? '' : '&post_type=' . $tipo))); ?>">Rivedi le bozze</a></small></div>
    <?php if (current_user_can('moderate_comments')): ?>
    <div class="mcdx-b-scheda"><span>Commenti da approvare</span><strong><?php echo $commenti; ?></strong>
      <small><a href="<?php echo esc_url(admin_url('edit-comments.php?comment_status=moderated')); ?>">Vai ai commenti</a></small></div>
    <?php endif; ?>
    <?php $bk = mcdx_admin_backup(); if ($bk):
        $tot = (int) ($bk['destinazioni'] ?? 0); $ok = (int) ($bk['riuscite'] ?? 0); $vecchio = time() - (int) $bk['ts'] > 2 * DAY_IN_SECONDS; ?>
    <div class="mcdx-b-scheda"><span>Copia di sicurezza</span><strong><?php echo esc_html(date_i18n('j F, H:i', (int) $bk['ts'] + (int) (get_option('gmt_offset') * HOUR_IN_SECONDS))); ?></strong>
      <small style="color:<?php echo ($ok < $tot || !$tot || $vecchio) ? '#b32d2e' : '#1f7a4d'; ?>">● <?php
        if (!$tot || !$ok) echo 'non riuscita: avvisa chi segue il sito';
        elseif ($ok < $tot) echo esc_html($ok . ' copie su ' . $tot . ': una non è riuscita');
        elseif ($vecchio) echo 'più vecchia di due giorni';
        else echo esc_html($tot === 1 ? '1 copia fuori dal server' : $tot . ' copie fuori dal server, in posti diversi'); ?></small></div>
    <?php endif; ?>
  </div>
  <?php if (!empty($_GET['fatto'])) { $m = ['inviata' => 'Richiesta inviata: ti risponderanno all\'indirizzo del tuo profilo.', 'errore' => 'Non è stato possibile inviare la richiesta: riprova più tardi.',
        'vuota' => 'Scrivi il messaggio prima di inviare.', 'indirizzo' => 'Indirizzo per l\'assistenza salvato.'][$_GET['fatto']] ?? '';
        if ($m) echo '<div class="notice ' . ($_GET['fatto'] === 'inviata' || $_GET['fatto'] === 'indirizzo' ? 'notice-success' : 'notice-error') . ' is-dismissible"><p>' . esc_html($m) . '</p></div>'; } ?>

  <div class="mcdx-b-righe">
    <section class="mcdx-b-scheda mcdx-b-largo">
      <h2>Ultime <?php echo esc_html(function_exists('mb_strtolower') ? mb_strtolower($og->labels->name) : strtolower($og->labels->name)); ?></h2>
      <?php if (!$ultime) echo '<p>Ancora niente: comincia dal pulsante in alto.</p>'; ?>
      <ul>
        <?php foreach ($ultime as $p): $st = $stati[$p->post_status] ?? [$p->post_status, '#646970']; ?>
          <li><a href="<?php echo esc_url(get_edit_post_link($p->ID)); ?>"><?php echo esc_html(get_the_title($p) ?: '(senza titolo)'); ?></a>
              <span style="color:<?php echo esc_attr($st[1]); ?>"><?php echo esc_html($st[0]); ?></span></li>
        <?php endforeach; ?>
      </ul>
    </section>
    <div class="mcdx-b-colonna">
    <section class="mcdx-b-scheda mcdx-b-grigio" id="assistenza">
      <h2>Serve una mano?</h2>
      <?php $as = mcdx_admin_assistenza(); if ($as): ?>
        <p>Scrivi una richiesta: ti risponde chi segue il sito.</p>
        <details><summary class="mcdx-b-vuoto">Chiedi assistenza</summary>
          <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" class="mcdx-b-modulo">
            <input type="hidden" name="action" value="mcdx_assistenza"><?php wp_nonce_field('mcdx-assistenza'); ?>
            <label>Oggetto<input type="text" name="oggetto" placeholder="Es. non riesco a cambiare un'immagine"></label>
            <label>Messaggio<textarea name="messaggio" rows="5" required placeholder="Cosa stavi facendo, in quale pagina, cosa è successo"></textarea></label>
            <button class="button button-primary" type="submit">Invia la richiesta</button>
          </form>
        </details>
      <?php else: ?>
        <p>Le richieste di assistenza non sono ancora attive.</p>
      <?php endif; ?>
      <?php if (current_user_can('manage_options')): ?>
        <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" class="mcdx-b-modulo mcdx-b-imposta">
          <input type="hidden" name="action" value="mcdx_assistenza_imposta"><?php wp_nonce_field('mcdx-assistenza-imposta'); ?>
          <label>Le richieste arrivano a (solo gli amministratori vedono questo campo)
            <input type="email" name="email" value="<?php echo esc_attr($as); ?>" placeholder="assistenza@…"></label>
          <button class="button" type="submit">Salva l'indirizzo</button>
        </form>
      <?php endif; ?>
    </section>
    <?php if (current_user_can('edit_theme_options')): ?>
    <section class="mcdx-b-scheda mcdx-b-bianco">
      <h2>Il sito</h2>
      <ul class="mcdx-b-link">
        <li><a href="<?php echo esc_url(admin_url('themes.php?page=mcdx-aspetto')); ?>">Colori, font e forme</a></li>
        <li><a href="<?php echo esc_url(admin_url('themes.php?page=mcdx-tema')); ?>">Logo, social e contatti</a></li>
        <li><a href="<?php echo esc_url(admin_url('nav-menus.php')); ?>">Menu</a></li>
        <li><a href="<?php echo esc_url(admin_url('edit.php?post_type=page')); ?>">Pagine</a></li>
      </ul>
    </section>
    <?php endif; ?>
    </div>
  </div>
</div>
<style>
  .mcdx-bacheca { max-width: 1180px; }
  .mcdx-bacheca h1, .mcdx-bacheca h2 { font-weight: 400; <?php if ($t['titoli']) echo 'font-family: ' . esc_attr($t['titoli']) . ';'; ?> }
  .mcdx-bacheca h1 { font-size: 30px; margin: 12px 0 4px; }
  .mcdx-bacheca h2 { font-size: 18px; margin: 0 0 10px; }
  .mcdx-b-testa { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 22px; }
  .mcdx-b-testa p { margin: 0; color: #5e5e5a; font-size: 14px; }
  .mcdx-b-azioni { display: flex; flex-wrap: wrap; gap: 10px; }
  .mcdx-b-azioni a { display: inline-flex; align-items: center; min-height: 42px; padding: 0 18px; border-radius: 6px; text-decoration: none; font-size: 14px; }
  .mcdx-b-pieno { background: <?php echo $a; ?>; color: <?php echo $sa; ?> !important; }
  .mcdx-b-vuoto { border: 1.5px solid <?php echo $s; ?>; color: <?php echo $s; ?> !important; }
  .mcdx-b-schede { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 16px; }
  .mcdx-b-scheda { background: #fff; border: 1px solid #dcdcd8; border-radius: 12px; padding: 18px 20px; display: flex; flex-direction: column; gap: 6px; }
  .mcdx-b-scheda > span { font-size: 13px; color: #5e5e5a; }
  .mcdx-b-scheda strong { font-size: 22px; font-weight: 400; }
  .mcdx-b-scheda small { font-size: 13px; }
  .mcdx-b-righe { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-start; }
  .mcdx-b-largo { flex: 2 1 420px; min-width: 0; }
  .mcdx-b-grigio { background: #ececea; border-color: #ececea; }
  .mcdx-b-scheda ul { list-style: none; margin: 0; padding: 0; }
  .mcdx-b-largo li { display: flex; justify-content: space-between; gap: 12px; padding: 11px 0; border-top: 1px solid #ececea; margin: 0; }
  .mcdx-b-largo li a { text-decoration: none; color: #141414; font-size: 14px; }
  .mcdx-b-largo li span { font-size: 13px; white-space: nowrap; }
  .mcdx-b-link li { margin: 0 0 8px; font-size: 14px; }
  .mcdx-b-colonna { flex: 1 1 280px; min-width: 0; display: flex; flex-direction: column; gap: 16px; }
  .mcdx-b-colonna .mcdx-b-grigio { flex: none; }
  .mcdx-b-grigio p { margin: 0; line-height: 1.5; color: #3a3a37; }
  .mcdx-b-grigio summary { display: inline-flex; align-items: center; min-height: 42px; padding: 0 18px; border-radius: 6px; cursor: pointer; list-style: none; margin-top: 6px; }
  .mcdx-b-grigio summary::-webkit-details-marker { display: none; }
  .mcdx-b-modulo { display: grid; gap: 10px; margin-top: 12px; }
  .mcdx-b-modulo label { display: grid; gap: 4px; font-size: 13px; color: #5e5e5a; }
  .mcdx-b-modulo input, .mcdx-b-modulo textarea { width: 100%; }
  .mcdx-b-modulo .button { justify-self: start; }
  .mcdx-b-imposta { border-top: 1px solid #dcdcd8; padding-top: 12px; }
</style>
<?php
}

// ---- Guida: le cose di tutti i giorni, in poche righe
function mcdx_admin_guida() {
    $og = get_post_type_object(mcdx_admin_tipo());
    $voce = function_exists('mb_strtolower') ? mb_strtolower($og->labels->singular_name) : strtolower($og->labels->singular_name);
    $voci = function_exists('mb_strtolower') ? mb_strtolower($og->labels->name) : strtolower($og->labels->name);
    $tema = current_user_can('edit_theme_options');
    $statico = function_exists('mcdx_static_status');
    $as = function_exists('mcdx_admin_assistenza') && mcdx_admin_assistenza();
    $sez = [
        ['Scrivere ' . ($og->labels->singular_name === 'Articolo' ? 'un articolo' : 'una nuova voce: ' . $voce),
         '<p>Dalla <a href="' . esc_url(admin_url('admin.php?page=mcdx-bacheca')) . '">Bacheca</a> premi «' . esc_html($og->labels->add_new_item) . '». Scrivi il titolo e il testo: '
         . 'ogni paragrafo è un blocco, e con <b>+</b> aggiungi titoli, elenchi, immagini, citazioni.</p>'
         . '<p>Nella barra a destra trovi l\'<b>immagine in evidenza</b> (quella che compare negli elenchi), le categorie e, se il sito li prevede, i campi in più (anno, voto…). '
         . 'Con «Salva bozza» resta privata; con «Pubblica» va online.</p>'],
        ['Le pagine a sezioni',
         '<p>Le pagine del sito (home, chi siamo…) sono fatte di <b>sezioni</b>: premi <b>+</b>, cerca la categoria «Sezioni del sito» e scegli la sezione. '
         . 'I testi si cambiano nella barra a destra; in «Sfondo e spazi» scegli colore di sfondo, immagine e spazio sopra e sotto. '
         . 'Per spostare una sezione usa le frecce sopra di lei; per toglierla, i tre puntini → Elimina.</p>'
         . '<p>Una pagina con le sezioni usa tutta la larghezza dello schermo.</p>'],
        ['Le immagini',
         '<p>Usa foto orizzontali di almeno 1600 pixel di larghezza; il sito le riduce da solo per telefoni e computer. '
         . 'Scrivi sempre il <b>testo alternativo</b> (che cosa si vede nella foto): serve a chi non vede e a Google. '
         . 'Usa solo immagini che hai il diritto di pubblicare.</p>'],
    ];
    if ($tema) $sez[] = ['Colori, font e logo',
         '<p>In <a href="' . esc_url(admin_url('themes.php?page=mcdx-aspetto')) . '">Aspetto MCDX</a> cambi colori, font e forme guardando l\'anteprima; «Ripristina il template» torna all\'originale. '
         . 'Logo, social e contatti sono in <a href="' . esc_url(admin_url('themes.php?page=mcdx-tema')) . '">Impostazioni del tema</a>, il menu in <a href="' . esc_url(admin_url('nav-menus.php')) . '">Aspetto → Menu</a>.</p>'];
    if ($statico) $sez[] = ['Quando le modifiche vanno online',
         '<p>Il sito che vedono i visitatori è una copia veloce di questo. Dopo una modifica la copia si aggiorna da sola entro qualche minuto; '
         . 'se hai fretta, «Pubblica ora» nella Bacheca. Lo stato è nella barra in alto («Modifiche da pubblicare», «Pubblicato…»).</p>'];
    $sez[] = ['Copie di sicurezza',
         '<p>Il sito viene salvato automaticamente più volte al giorno, in posti diversi. La Bacheca mostra l\'ultima copia. '
         . 'Se hai cancellato qualcosa per sbaglio, controlla prima il cestino di ' . esc_html($voci) . ' e pagine; altrimenti chiedi a chi segue il sito di recuperarla.</p>'];
    $sez[] = ['Serve una mano?',
         $as ? '<p>Nella <a href="' . esc_url(admin_url('admin.php?page=mcdx-bacheca#assistenza')) . '">Bacheca</a>, «Chiedi assistenza»: scrivi cosa stavi facendo e in quale pagina. Ti rispondono all\'email del tuo profilo.</p>'
             : '<p>Scrivi a chi segue il sito, spiegando cosa stavi facendo e in quale pagina.</p>'];
    echo '<div class="wrap mcdx-guida"><h1>Guida</h1><p class="mcdx-g-sotto">Le cose di tutti i giorni, in poche righe.</p><div class="mcdx-g-griglia">';
    foreach ($sez as $i => $s) echo '<section class="mcdx-b-scheda"><h2><span>' . ($i + 1) . '</span> ' . esc_html($s[0]) . '</h2>' . wp_kses_post($s[1]) . '</section>';
    echo '</div></div><style>
      .mcdx-guida { max-width: 1100px; } .mcdx-guida h1 { font-size: 30px; font-weight: 400; margin: 12px 0 4px; } .mcdx-g-sotto { color: #5e5e5a; margin: 0 0 20px; }
      .mcdx-g-griglia { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }
      .mcdx-guida .mcdx-b-scheda { background: #fff; border: 1px solid #dcdcd8; border-radius: 12px; padding: 18px 22px; }
      .mcdx-guida h2 { font-size: 18px; font-weight: 400; margin: 0 0 8px; display: flex; gap: 10px; align-items: center; }
      .mcdx-guida h2 span { display: inline-grid; place-items: center; width: 26px; height: 26px; border-radius: 6px; background: #141414; color: #fff; font-size: 13px; }
      .mcdx-guida p { font-size: 14px; line-height: 1.6; color: #3a3a37; margin: 0 0 8px; }
    </style>';
}

