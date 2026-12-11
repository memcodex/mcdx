<?php
/**
 * Plugin Name:       MCDX Migrate
 * Plugin URI:        https://docs.mcdx.dev/
 * Description:       Prepara il sito (file e database) per il trasferimento su un nuovo server, a piccoli passi e senza limiti di dimensione. Strumenti → MCDX Migrate.
 * Version:           1.0.0
 * Requires at least: 4.6
 * Requires PHP:      5.6
 * Author:            Memcodex
 * Author URI:        https://mcdx.dev
 * License:           GPL-2.0-or-later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       mcdx-migrate
 */
if (!defined('ABSPATH')) { exit; }

define('MCDX_MIGRATE_OPT', 'mcdx_migrate_state');
defined('MCDX_MIGRATE_STEP') || define('MCDX_MIGRATE_STEP', 8);          // secondi di lavoro per ogni passo (sotto i limiti degli hosting)
defined('MCDX_MIGRATE_ROWS') || define('MCDX_MIGRATE_ROWS', 500);        // righe lette per query
define('MCDX_MIGRATE_TTL', 2 * DAY_IN_SECONDS);

/* ---------------------------------------------------------------- stato e percorsi */
function mcdx_migrate_state() { return get_option(MCDX_MIGRATE_OPT, array()); }
function mcdx_migrate_save($s) { update_option(MCDX_MIGRATE_OPT, $s, false); }
function mcdx_migrate_root() { $u = wp_upload_dir(null, false); return array($u['basedir'], $u['baseurl']); }
function mcdx_migrate_dir($key) { list($d) = mcdx_migrate_root(); return $d . '/mcdx-migrate-' . $key; }
function mcdx_migrate_url($key) { list(, $u) = mcdx_migrate_root(); return $u . '/mcdx-migrate-' . $key . '/'; }

function mcdx_migrate_rmdir($dir) {
    if (!is_dir($dir)) { return; }
    foreach (scandir($dir) as $f) {
        if ($f === '.' || $f === '..') { continue; }
        $p = $dir . '/' . $f;
        is_dir($p) && !is_link($p) ? mcdx_migrate_rmdir($p) : @unlink($p);
    }
    @rmdir($dir);
}

function mcdx_migrate_cleanup() {
    list($base) = mcdx_migrate_root();
    foreach ((array) glob($base . '/mcdx-migrate-*', GLOB_ONLYDIR) as $d) { mcdx_migrate_rmdir($d); }
    delete_option(MCDX_MIGRATE_OPT);
}

/* esportazioni vecchie: eliminate da sole dopo due giorni */
add_action('mcdx_migrate_expire', 'mcdx_migrate_cleanup');
register_deactivation_hook(__FILE__, function () {
    mcdx_migrate_cleanup();
    wp_clear_scheduled_hook('mcdx_migrate_expire');
});

/* mcdx, a trasferimento finito, chiede di cancellare l'esportazione (serve la chiave) */
function mcdx_migrate_remote_delete() {
    $s = mcdx_migrate_state();
    $k = isset($_REQUEST['key']) ? (string) $_REQUEST['key'] : '';
    if (empty($s['key']) || !hash_equals($s['key'], $k)) { status_header(403); exit('no'); }
    mcdx_migrate_cleanup();
    exit('ok');
}
add_action('wp_ajax_nopriv_mcdx_migrate_delete', 'mcdx_migrate_remote_delete');
add_action('wp_ajax_mcdx_migrate_delete', 'mcdx_migrate_remote_delete');

/* ---------------------------------------------------------------- database */
function mcdx_migrate_tables() {
    global $wpdb;
    $all = $wpdb->get_col("SHOW FULL TABLES WHERE Table_type = 'BASE TABLE'");
    $mine = array();
    foreach ($all as $t) { if (strpos($t, $wpdb->base_prefix) === 0) { $mine[] = $t; } }
    return $mine ? $mine : $all;
}

function mcdx_migrate_quote($v) {
    global $wpdb;
    if ($v === null) { return 'NULL'; }
    if ($wpdb->dbh instanceof mysqli) { return "'" . mysqli_real_escape_string($wpdb->dbh, $v) . "'"; }
    return "'" . str_replace(array("\\", "\0", "\n", "\r", "'", '"', "\x1a"), array("\\\\", "\\0", "\\n", "\\r", "\\'", '\\"', "\\Z"), $v) . "'";
}

function mcdx_migrate_pk($table) {  // chiave primaria numerica su una colonna: lettura a blocchi veloce
    global $wpdb;
    $keys = $wpdb->get_results("SHOW KEYS FROM `$table` WHERE Key_name = 'PRIMARY'", ARRAY_A);
    if (count($keys) !== 1) { return ''; }
    $col = $keys[0]['Column_name'];
    $type = $wpdb->get_var($wpdb->prepare("SHOW COLUMNS FROM `$table` LIKE %s", $col), 1);
    return preg_match('/int/i', (string) $type) ? $col : '';
}

function mcdx_migrate_db_step(&$s, $deadline) {
    global $wpdb;
    $gz = gzopen($s['dir'] . '/database.sql.gz', 'ab6');
    if (!$gz) { throw new Exception('Impossibile scrivere il file del database.'); }
    if ($s['t'] === 0 && $s['last'] === null && $s['off'] === 0) {
        gzwrite($gz, "-- Esportazione MCDX Migrate di " . home_url() . " del " . gmdate('c') . "\n"
            . "SET NAMES utf8mb4;\nSET FOREIGN_KEY_CHECKS=0;\nSET SQL_MODE='NO_AUTO_VALUE_ON_ZERO';\n\n");
    }
    while ($s['t'] < count($s['tables']) && microtime(true) < $deadline) {
        $t = $s['tables'][$s['t']];
        if ($s['last'] === null && $s['off'] === 0) {
            $create = $wpdb->get_row("SHOW CREATE TABLE `$t`", ARRAY_N);
            gzwrite($gz, "DROP TABLE IF EXISTS `$t`;\n" . $create[1] . ";\n\n");
            $s['pk'] = mcdx_migrate_pk($t);
            $s['last'] = $s['pk'] ? '' : null;
        }
        if ($s['pk']) {
            $where = $s['last'] === '' ? '' : $wpdb->prepare(" WHERE `{$s['pk']}` > %d", $s['last']);
            $rows = $wpdb->get_results("SELECT * FROM `$t`$where ORDER BY `{$s['pk']}` LIMIT " . MCDX_MIGRATE_ROWS, ARRAY_A);
        } else {
            $rows = $wpdb->get_results("SELECT * FROM `$t` LIMIT " . (int) $s['off'] . ', ' . MCDX_MIGRATE_ROWS, ARRAY_A);
        }
        if ($wpdb->last_error) { throw new Exception('Errore nella lettura di ' . $t . ': ' . $wpdb->last_error); }
        if ($rows) {
            $cols = '`' . implode('`, `', array_keys($rows[0])) . '`';
            $vals = array();
            foreach ($rows as $r) {
                $vals[] = '(' . implode(', ', array_map('mcdx_migrate_quote', array_values($r))) . ')';
                if (count($vals) === 100) { gzwrite($gz, "INSERT INTO `$t` ($cols) VALUES\n" . implode(",\n", $vals) . ";\n"); $vals = array(); }
            }
            if ($vals) { gzwrite($gz, "INSERT INTO `$t` ($cols) VALUES\n" . implode(",\n", $vals) . ";\n"); }
            $s['rows'] += count($rows);
            if ($s['pk']) { $last = end($rows); $s['last'] = $last[$s['pk']]; } else { $s['off'] += count($rows); }
        }
        if (count($rows) < MCDX_MIGRATE_ROWS) {  // tabella finita
            gzwrite($gz, "\n");
            $s['t']++; $s['last'] = null; $s['off'] = 0; $s['pk'] = '';
        }
    }
    gzclose($gz);
    if ($s['t'] >= count($s['tables'])) {
        $gz = gzopen($s['dir'] . '/database.sql.gz', 'ab6');
        gzwrite($gz, "SET FOREIGN_KEY_CHECKS=1;\n");
        gzclose($gz);
        $s['phase'] = 'list';
    }
    $s['msg'] = sprintf('Database: tabella %d di %d, %s righe', min($s['t'] + 1, count($s['tables'])), count($s['tables']), number_format_i18n($s['rows']));
}

/* ---------------------------------------------------------------- elenco dei file */
function mcdx_migrate_skip($rel) {
    static $skip = array(
        'wp-content/cache', 'wp-content/upgrade', 'wp-content/upgrade-temp-backup', 'wp-content/updraft',
        'wp-content/ai1wm-backups', 'wp-content/backups-dup-lite', 'wp-content/backups-dup-pro', 'wp-content/wpvividbackups',
        'wp-content/backup-db', 'wp-content/backups', 'wp-content/wflogs', 'wp-content/litespeed', 'wp-content/et-cache',
        'wp-snapshots', '.git', '.svn', 'node_modules', 'cgi-bin', '.well-known', '.trash', '.cache',
    );
    if (in_array($rel, $skip, true)) { return true; }
    if (preg_match('#(^|/)mcdx-migrate-[0-9a-f]{32}$#', $rel)) { return true; }
    if (preg_match('#^wp-content/uploads/(backwpup|backup|ithemes-security/backups|pb_backupbuddy)#', $rel)) { return true; }
    return false;
}

function mcdx_migrate_list(&$s) {
    $root = rtrim(ABSPATH, '/');
    $out = fopen($s['dir'] . '/list.txt', 'w');
    $n = 0; $bytes = 0;
    $it = new RecursiveIteratorIterator(
        new RecursiveCallbackFilterIterator(
            new RecursiveDirectoryIterator($root, FilesystemIterator::SKIP_DOTS),
            function ($f) use ($root) {
                $rel = ltrim(substr($f->getPathname(), strlen($root)), '/');
                if ($f->isLink()) { return false; }
                if ($f->isDir()) { return !mcdx_migrate_skip($rel); }
                return !preg_match('/(^|\/)(error_log|php_errorlog|debug\.log|\.DS_Store)$|\.(sql|sql\.gz|wpress|log)$/i', $rel);
            }),
        RecursiveIteratorIterator::LEAVES_ONLY, RecursiveIteratorIterator::CATCH_GET_CHILD);
    foreach ($it as $f) {
        if (!$f->isFile() || !$f->isReadable()) { continue; }
        fwrite($out, ltrim(substr($f->getPathname(), strlen($root)), '/') . "\n");
        $n++; $bytes += $f->getSize();
    }
    // wp-config.php fuori dalla cartella del sito (una cartella più su): lo includo nella radice
    if (!file_exists(ABSPATH . 'wp-config.php') && file_exists(dirname(ABSPATH) . '/wp-config.php')) {
        fwrite($out, "../wp-config.php\n"); $n++;
    }
    fclose($out);
    $s['files'] = $n; $s['bytes'] = $bytes; $s['fi'] = 0; $s['fo'] = 0; $s['lpos'] = 0; $s['done_bytes'] = 0;
    $s['phase'] = 'files';
    $s['msg'] = sprintf('File: %s file, %s', number_format_i18n($n), size_format($bytes));
}

/* ---------------------------------------------------------------- archivio tar.gz (scritto a pezzi) */
function mcdx_migrate_tar_header($name, $size, $mtime, $type = '0') {
    $h = str_pad($name, 100, "\0")
        . str_pad('0000644', 7, '0', STR_PAD_LEFT) . "\0"
        . str_pad(decoct(0), 7, '0', STR_PAD_LEFT) . "\0"
        . str_pad(decoct(0), 7, '0', STR_PAD_LEFT) . "\0"
        . str_pad(decoct($size), 11, '0', STR_PAD_LEFT) . "\0"
        . str_pad(decoct($mtime), 11, '0', STR_PAD_LEFT) . "\0"
        . '        ' . $type . str_repeat("\0", 100)
        . "ustar\0" . '00' . str_repeat("\0", 32) . str_repeat("\0", 32)
        . str_repeat("\0", 8) . str_repeat("\0", 8) . str_repeat("\0", 155) . str_repeat("\0", 12);
    $sum = 0;
    for ($i = 0; $i < 512; $i++) { $sum += ord($h[$i]); }
    return substr_replace($h, str_pad(decoct($sum), 6, '0', STR_PAD_LEFT) . "\0 ", 148, 8);
}

function mcdx_migrate_tar_entry($gz, $name, $size, $mtime) {
    if (strlen($name) > 99) {  // nome lungo: estensione GNU (la capiscono tar e Python)
        gzwrite($gz, mcdx_migrate_tar_header('././@LongLink', strlen($name) + 1, 0, 'L'));
        $data = $name . "\0";
        gzwrite($gz, $data . str_repeat("\0", (512 - strlen($data) % 512) % 512));
        $name = substr($name, 0, 99);
    }
    gzwrite($gz, mcdx_migrate_tar_header($name, $size, $mtime));
}

function mcdx_migrate_files_step(&$s, $deadline) {
    $root = rtrim(ABSPATH, '/');
    $list = fopen($s['dir'] . '/list.txt', 'r');
    fseek($list, $s['lpos']);
    $gz = gzopen($s['dir'] . '/files.tar.gz', 'ab6');
    if (!$gz) { throw new Exception('Impossibile scrivere l\'archivio dei file.'); }
    while (microtime(true) < $deadline && ($line = fgets($list)) !== false) {
        $rel = rtrim($line, "\n");
        $path = $root . '/' . $rel;
        $name = $rel === '../wp-config.php' ? 'wp-config.php' : $rel;
        if ($s['fo'] === 0) {  // nuovo file: intestazione con la dimensione di adesso
            clearstatcache(true, $path);
            $size = @filesize($path);
            if ($size === false) { $s['lpos'] = ftell($list); $s['fi']++; continue; }  // sparito nel frattempo
            $s['fsize'] = $size;
            mcdx_migrate_tar_entry($gz, $name, $size, (int) @filemtime($path));
        }
        $fh = @fopen($path, 'rb');
        if ($fh) { fseek($fh, $s['fo']); }
        while ($s['fo'] < $s['fsize']) {
            $want = min(1048576, $s['fsize'] - $s['fo']);
            $buf = $fh ? fread($fh, $want) : '';
            if ($buf === false || $buf === '') { $buf = str_repeat("\0", $want); }  // file accorciato: completo con zeri
            gzwrite($gz, $buf);
            $s['fo'] += strlen($buf); $s['done_bytes'] += strlen($buf);
            if (microtime(true) >= $deadline && $s['fo'] < $s['fsize']) { break; }
        }
        if ($fh) { fclose($fh); }
        if ($s['fo'] < $s['fsize']) {  // file grande: si riprende al prossimo passo
            fseek($list, $s['lpos']);
            break;
        }
        $pad = (512 - $s['fsize'] % 512) % 512;
        if ($pad) { gzwrite($gz, str_repeat("\0", $pad)); }
        $s['fo'] = 0; $s['fi']++;
        $s['lpos'] = ftell($list);
    }
    $eof = feof($list) || fgets($list) === false;
    fclose($list);
    if ($s['fi'] >= $s['files'] || ($eof && $s['fo'] === 0)) {
        gzwrite($gz, str_repeat("\0", 1024));  // fine dell'archivio
        $s['phase'] = 'finish';
    }
    gzclose($gz);
    $s['msg'] = sprintf('File: %s di %s (%s di %s)', number_format_i18n($s['fi']), number_format_i18n($s['files']),
        size_format($s['done_bytes']), size_format($s['bytes']));
}

function mcdx_migrate_finish(&$s) {
    global $wpdb, $wp_version;
    @unlink($s['dir'] . '/list.txt');
    $m = array(
        'mcdx_migrate' => 1,
        'home' => home_url(), 'siteurl' => site_url(),
        'table_prefix' => $wpdb->base_prefix, 'wp_version' => $wp_version, 'php_version' => PHP_VERSION,
        'multisite' => is_multisite(),
        'files' => $s['files'], 'bytes' => $s['bytes'], 'rows' => $s['rows'],
        'archive' => 'files.tar.gz', 'database' => 'database.sql.gz',
        'archive_size' => filesize($s['dir'] . '/files.tar.gz'), 'database_size' => filesize($s['dir'] . '/database.sql.gz'),
        'delete_url' => admin_url('admin-ajax.php?action=mcdx_migrate_delete'),
        'created' => gmdate('c'),
    );
    file_put_contents($s['dir'] . '/manifest.json', wp_json_encode($m));
    $s['phase'] = 'done';
    $s['url'] = mcdx_migrate_url($s['key']);
    $s['msg'] = 'Esportazione pronta: ' . size_format($m['archive_size'] + $m['database_size']);
    wp_clear_scheduled_hook('mcdx_migrate_expire');
    wp_schedule_single_event(time() + MCDX_MIGRATE_TTL, 'mcdx_migrate_expire');
}

/* ---------------------------------------------------------------- passi (AJAX) */
add_action('wp_ajax_mcdx_migrate_step', function () {
    if (!current_user_can('manage_options') || !check_ajax_referer('mcdx_migrate', 'nonce', false)) {
        wp_send_json_error('Non permesso', 403);
    }
    @set_time_limit(120);
    @ignore_user_abort(true);
    $deadline = microtime(true) + MCDX_MIGRATE_STEP;
    $s = mcdx_migrate_state();
    try {
        if (!empty($_POST['start'])) {
            mcdx_migrate_cleanup();
            $key = md5(wp_generate_password(64, true, true) . microtime() . mt_rand());
            $dir = mcdx_migrate_dir($key);
            if (!wp_mkdir_p($dir)) { throw new Exception('Impossibile creare la cartella in wp-content/uploads.'); }
            file_put_contents($dir . '/index.html', '');
            file_put_contents($dir . '/.htaccess', "Options -Indexes\n");
            $s = array('key' => $key, 'dir' => $dir, 'phase' => 'db', 'tables' => mcdx_migrate_tables(),
                       't' => 0, 'last' => null, 'off' => 0, 'pk' => '', 'rows' => 0, 'started' => time());
        }
        if (empty($s['phase'])) { throw new Exception('Nessuna esportazione in corso.'); }
        switch ($s['phase']) {
            case 'db':     mcdx_migrate_db_step($s, $deadline); break;
            case 'list':   mcdx_migrate_list($s); break;
            case 'files':  mcdx_migrate_files_step($s, $deadline); break;
            case 'finish': mcdx_migrate_finish($s); break;
        }
        mcdx_migrate_save($s);
        $pct = 0;
        if ($s['phase'] === 'db') { $pct = 5 + (int) (20 * $s['t'] / max(1, count($s['tables']))); }
        elseif ($s['phase'] === 'list') { $pct = 25; }
        elseif ($s['phase'] === 'files') { $pct = 27 + (int) (70 * $s['done_bytes'] / max(1, $s['bytes'])); }
        elseif ($s['phase'] === 'finish') { $pct = 98; }
        else { $pct = 100; }
        wp_send_json_success(array('phase' => $s['phase'], 'msg' => $s['msg'], 'pct' => $pct,
            'command' => $s['phase'] === 'done' ? mcdx_migrate_command($s) : ''));
    } catch (Exception $e) {
        wp_send_json_error($e->getMessage());
    }
});

function mcdx_migrate_command($s) {
    $host = preg_replace('#^www\.#', '', (string) parse_url(home_url(), PHP_URL_HOST));
    return 'mcdx import ' . $host . ' --from ' . $s['url'];
}

/* ---------------------------------------------------------------- pagina in Strumenti */
add_action('admin_menu', function () {
    add_management_page('MCDX Migrate', 'MCDX Migrate', 'manage_options', 'mcdx-migrate', 'mcdx_migrate_page');
});

function mcdx_migrate_page() {
    global $wpdb;
    $s = mcdx_migrate_state();
    if (isset($_POST['mcdx_migrate_delete_now']) && check_admin_referer('mcdx_migrate_del')) { mcdx_migrate_cleanup(); $s = array(); }
    $db = (float) $wpdb->get_var($wpdb->prepare("SELECT SUM(data_length + index_length) FROM information_schema.TABLES WHERE table_schema = %s", DB_NAME));
    list($base) = mcdx_migrate_root();
    $free = function_exists('disk_free_space') ? @disk_free_space($base) : false;
    ?>
    <div class="wrap">
      <h1>MCDX Migrate</h1>
      <p>Crea una copia compressa del sito (file e database) da trasferire su un server gestito con MCDX JAM Suite (mcdx).
         Il sito resta online e non viene modificato. Al termine trovi il comando da lanciare sul nuovo server.</p>
      <p>Database: <strong><?php echo esc_html(size_format($db)); ?></strong>
      <?php if ($free !== false) { ?> · spazio libero sull'hosting: <strong><?php echo esc_html(size_format($free)); ?></strong><?php } ?></p>
      <p class="description">Restano fuori: cache, backup di altri plugin, log e la cartella <code>.git</code>.
         L'esportazione si cancella da sola dopo due giorni, quando mcdx ha finito l'importazione, o con il pulsante qui sotto.</p>

      <p><button type="button" class="button button-primary" id="sx-start">Crea esportazione</button></p>
      <div id="sx-box" style="display:none;max-width:720px">
        <div style="background:#dcdcde;height:18px;border-radius:3px;overflow:hidden">
          <div id="sx-bar" style="background:#2271b1;height:18px;width:0"></div></div>
        <p id="sx-msg">Avvio…</p>
      </div>
      <div id="sx-done" style="<?php echo (!empty($s['phase']) && $s['phase'] === 'done') ? '' : 'display:none'; ?>;max-width:900px">
        <h2>Pronto</h2>
        <p>Sul nuovo server lancia (cambia il dominio se il sito andrà su un indirizzo diverso):</p>
        <p><input type="text" readonly id="sx-cmd" class="large-text code" onclick="this.select()"
           value="<?php echo !empty($s['phase']) && $s['phase'] === 'done' ? esc_attr(mcdx_migrate_command($s)) : ''; ?>"></p>
        <p class="description">L'indirizzo contiene una chiave segreta: non condividerlo. L'archivio include wp-config.php.</p>
        <form method="post"><?php wp_nonce_field('mcdx_migrate_del'); ?>
          <button class="button" name="mcdx_migrate_delete_now" value="1">Elimina l'esportazione</button></form>
      </div>
    </div>
    <script>
    jQuery(function ($) {
      var nonce = <?php echo wp_json_encode(wp_create_nonce('mcdx_migrate')); ?>, fails = 0;
      function step(first) {
        $.post(ajaxurl, {action: 'mcdx_migrate_step', nonce: nonce, start: first ? 1 : 0})
          .done(function (r) {
            if (!r || !r.success) { $('#sx-msg').text('Errore: ' + (r && r.data ? r.data : 'risposta non valida')); $('#sx-start').prop('disabled', false); return; }
            fails = 0;
            $('#sx-bar').css('width', r.data.pct + '%'); $('#sx-msg').text(r.data.msg);
            if (r.data.phase === 'done') { $('#sx-cmd').val(r.data.command); $('#sx-done').show(); $('#sx-start').prop('disabled', false); }
            else { step(false); }
          })
          .fail(function () {   // errore di rete o timeout dell'hosting: riprovo qualche volta
            if (++fails <= 5) { $('#sx-msg').text('Nuovo tentativo…'); setTimeout(function () { step(false); }, 3000); }
            else { $('#sx-msg').text('Il server non risponde: riprova più tardi o contatta l\'hosting.'); $('#sx-start').prop('disabled', false); }
          });
      }
      $('#sx-start').on('click', function () {
        $(this).prop('disabled', true); $('#sx-done').hide(); $('#sx-box').show(); step(true);
      });
    });
    </script>
    <?php
}
