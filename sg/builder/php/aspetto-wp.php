<?php
/**
 * MCDX Sites – pannello «Aspetto MCDX» (Aspetto → Aspetto MCDX).
 *
 * Una pagina sola, con l'anteprima del sito accanto: colori della tavolozza del template, font di titoli e testo,
 * regolazioni di MCDX Mood (angoli, ombre, larghezza). Scrive le variabili che il CSS del tema legge già
 * (--mcdx-c-<colore>, --mcdx-f-testo|titoli, --font-testo|titoli, --raggio, --ombra-forza, --larghezza):
 * il CSS del template non si tocca, «Ripristina» torna ai valori del template.
 * Le scelte valgono per il sito, per l'editor e per la copia statica.
 */
if (!defined('ABSPATH')) exit;

function mcdx_aspetto_salvato() {
    $a = get_option('mcdx_aspetto', []);
    return is_array($a) ? $a : [];
}

// colori del template (theme.json), senza le modifiche fatte in Aspetto → Editor → Stili
function mcdx_aspetto_tavolozza() {
    $f = get_theme_file_path('theme.json');
    $j = is_readable($f) ? json_decode(file_get_contents($f), true) : [];
    $p = $j['settings']['color']['palette'] ?? [];
    return array_values(array_filter($p, function ($c) { return !empty($c['slug']) && !empty($c['color']); }));
}

// font tra cui scegliere: quelli del template (theme.json e @font-face del CSS del tema) + quelli di sistema
function mcdx_aspetto_font() {
    $f = get_theme_file_path('theme.json');
    $j = is_readable($f) ? json_decode(file_get_contents($f), true) : [];
    $out = [];
    foreach ($j['settings']['typography']['fontFamilies'] ?? [] as $x) {
        if (!empty($x['fontFamily'])) $out[$x['fontFamily']] = preg_replace('/^(Titoli|Testo) \((.+)\)$/', '$2', $x['name'] ?? $x['fontFamily']);
    }
    $css = array_merge(glob(get_theme_file_path('*.css')) ?: [], glob(get_theme_file_path('assets/*.css')) ?: [], glob(get_theme_file_path('css/*.css')) ?: []);
    foreach ($css as $c) {
        if (preg_match_all('/@font-face\s*\{[^}]*font-family:\s*["\']?([^"\';}]+)["\']?/i', (string) file_get_contents($c), $m)) {
            foreach (array_unique($m[1]) as $n) {
                $n = trim($n);
                $gen = preg_match('/mono|code/i', $n) ? 'monospace' : 'sans-serif';
                $v = '"' . $n . '", ' . $gen;
                if (!array_filter(array_keys($out), function ($k) use ($n) { return stripos($k, $n) !== false; })) $out[$v] = $n;
            }
        }
    }
    $sistema = [
        "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif" => 'Sistema (come il telefono o il computer)',
        "'Helvetica Neue', Helvetica, Arial, sans-serif" => 'Senza grazie classico (Helvetica, Arial)',
        "Georgia, 'Times New Roman', serif" => 'Con grazie (Georgia)',
        "'Iowan Old Style', 'Palatino Linotype', Palatino, 'Book Antiqua', Georgia, serif" => 'Con grazie elegante (Palatino)',
        "ui-rounded, 'SF Pro Rounded', 'Nunito', system-ui, sans-serif" => 'Arrotondato',
        "ui-monospace, 'SF Mono', Menlo, Consolas, monospace" => 'Monospaziato',
    ];
    foreach ($sistema as $v => $n) if (!isset($out[$v])) $out[$v] = $n;
    foreach (mcdx_font_caricati() as $f) $out['"' . $f['nome'] . '", ' . ($f['generico'] ?? 'sans-serif')] = $f['nome'] . ' (caricato)';
    return $out;
}

function mcdx_aspetto_regolazioni() {
    return function_exists('mcdx_regolazioni') ? mcdx_regolazioni() : [];
}

// le variabili scelte: dopo quelle del tema (wp_head 99), senza @layer: vincono sul CSS del template
function mcdx_aspetto_css() {
    $a = mcdx_aspetto_salvato();
    $css = '';
    foreach (($a['colori'] ?? []) as $slug => $hex) {
        if (preg_match('/^#[0-9a-f]{6}$/i', $hex)) $css .= '--mcdx-c-' . sanitize_key($slug) . ':' . $hex . ';';
    }
    foreach (['testo', 'titoli'] as $k) {
        if (!empty($a['f_' . $k])) $css .= '--mcdx-f-' . $k . ':' . $a['f_' . $k] . ';--font-' . $k . ':' . $a['f_' . $k] . ';';
    }
    return mcdx_font_caricati_css() . ($css ? ':root:root:root{' . wp_strip_all_tags($css) . '}' : '') . mcdx_aspetto_zone_css($a['zone'] ?? []);
}

// sfondi e colori del testo di sito, testata e piè di pagina (classi mcdx-testata e mcdx-piede-sito, messe dal generatore)
function mcdx_aspetto_zone() {
    return [
        'sito_sfondo'    => ['Sfondo del sito', 'html body{background-color:%s}'],
        'testata_sfondo' => ['Sfondo della testata', 'html body .mcdx-testata{background:%s}'],
        'testata_testo'  => ['Testo e menu della testata', 'html body .mcdx-testata,html body .mcdx-testata a{color:%s}'],
        'piede_sfondo'   => ['Sfondo del piè di pagina', 'html body .mcdx-piede-sito{background:%s}'],
        'piede_testo'    => ['Testo del piè di pagina', 'html body .mcdx-piede-sito,html body .mcdx-piede-sito a,html body .mcdx-piede-sito p{color:%s}'],
    ];
}
function mcdx_aspetto_zone_css($z) {
    $css = '';
    foreach (mcdx_aspetto_zone() as $k => $d) if (!empty($z[$k]) && preg_match('/^#[0-9a-f]{6}$/i', $z[$k])) $css .= sprintf($d[1], $z[$k]);
    return $css;
}

// ---- font caricati (Glacial Indifference, il font del cliente…): file in uploads/mcdx-font, @font-face nel sito
function mcdx_font_caricati() {
    $l = get_option('mcdx_font_caricati', []);
    return is_array($l) ? array_values(array_filter($l, function ($f) { return !empty($f['nome']) && !empty($f['file']); })) : [];
}
function mcdx_font_caricati_css() {
    $fmt = ['woff2' => 'woff2', 'woff' => 'woff', 'ttf' => 'truetype', 'otf' => 'opentype'];
    $css = '';
    $base = wp_get_upload_dir();
    foreach (mcdx_font_caricati() as $f) {
        $url = trailingslashit($base['baseurl']) . 'mcdx-font/' . rawurlencode($f['file']);
        $ext = strtolower(pathinfo($f['file'], PATHINFO_EXTENSION));
        $css .= '@font-face{font-family:"' . str_replace(['"', '\\', '<'], '', $f['nome']) . '";src:url("' . esc_url($url) . '") format("' . ($fmt[$ext] ?? 'woff2') . '");'
              . 'font-weight:' . (int) ($f['peso'] ?? 400) . ';font-style:normal;font-display:swap}';
    }
    return $css;
}
add_action('admin_post_mcdx_font_carica', function () {
    if (!current_user_can('edit_theme_options')) wp_die('Permesso negato.');
    check_admin_referer('mcdx-font');
    $vai = function ($m) { wp_safe_redirect(admin_url('themes.php?page=mcdx-aspetto&font=' . $m . '#font')); exit; };
    $nome = trim(preg_replace('/[^\p{L}\p{N} \-]+/u', '', wp_unslash($_POST['nome'] ?? '')));
    $f = $_FILES['file'] ?? null;
    if ($nome === '' || !$f || !empty($f['error']) || !is_uploaded_file($f['tmp_name'])) $vai('manca');
    $ext = strtolower(pathinfo($f['name'], PATHINFO_EXTENSION));
    if (!in_array($ext, ['woff2', 'woff', 'ttf', 'otf'], true) || $f['size'] > 5 * MB_IN_BYTES) $vai('formato');
    $head = (string) file_get_contents($f['tmp_name'], false, null, 0, 4);
    if (!in_array($head, ['wOF2', 'wOFF', "\x00\x01\x00\x00", 'OTTO', 'true'], true)) $vai('formato');   // è davvero un font
    $dir = trailingslashit(wp_get_upload_dir()['basedir']) . 'mcdx-font';
    wp_mkdir_p($dir);
    $peso = max(100, min(900, (int) ($_POST['peso'] ?? 400)));
    $file = sanitize_title($nome) . '-' . $peso . '.' . $ext;
    if (!move_uploaded_file($f['tmp_name'], $dir . '/' . $file)) $vai('errore');
    @chmod($dir . '/' . $file, 0644);
    $l = array_values(array_filter(mcdx_font_caricati(), function ($x) use ($file) { return $x['file'] !== $file; }));
    $l[] = ['nome' => $nome, 'file' => $file, 'peso' => $peso, 'generico' => (($_POST['generico'] ?? '') === 'serif' ? 'serif' : 'sans-serif')];
    update_option('mcdx_font_caricati', $l);
    $vai('ok');
});
add_action('admin_post_mcdx_font_togli', function () {
    if (!current_user_can('edit_theme_options')) wp_die('Permesso negato.');
    check_admin_referer('mcdx-font');
    $file = basename(wp_unslash($_POST['file'] ?? ''));
    $l = array_values(array_filter(mcdx_font_caricati(), function ($x) use ($file) { return $x['file'] !== $file; }));
    update_option('mcdx_font_caricati', $l);
    if ($file !== '') @unlink(trailingslashit(wp_get_upload_dir()['basedir']) . 'mcdx-font/' . $file);
    wp_safe_redirect(admin_url('themes.php?page=mcdx-aspetto&font=tolto#font')); exit;
});
add_action('wp_head', function () { $c = mcdx_aspetto_css(); if ($c) echo '<style id="mcdx-aspetto">' . $c . "</style>\n"; }, 100);
add_filter('block_editor_settings_all', function ($s) {
    $c = mcdx_aspetto_css();
    if ($c) $s['styles'][] = ['css' => $c];
    return $s;
}, 20);

// anteprima nel pannello: il sito senza la barra di amministrazione
add_action('init', function () {
    if (isset($_GET['mcdx_anteprima']) && current_user_can('edit_theme_options')) add_filter('show_admin_bar', '__return_false');
});

add_action('admin_menu', function () {
    add_theme_page('Aspetto MCDX', 'Aspetto MCDX', 'edit_theme_options', 'mcdx-aspetto', 'mcdx_aspetto_pagina', 0);
});

add_action('admin_post_mcdx_aspetto', function () {
    if (!current_user_can('edit_theme_options')) wp_die('Permesso negato.');
    check_admin_referer('mcdx-aspetto');
    $tema = get_option('mcdx_tema', []);
    if (!is_array($tema)) $tema = [];
    if (!empty($_POST['ripristina'])) {
        delete_option('mcdx_aspetto');
        foreach (array_keys(mcdx_aspetto_regolazioni()) as $k) unset($tema['_r_' . $k]);
        update_option('mcdx_tema', $tema);
        wp_safe_redirect(admin_url('themes.php?page=mcdx-aspetto&fatto=ripristinato'));
        exit;
    }
    $in = wp_unslash($_POST['a'] ?? []);
    $a = ['colori' => []];
    foreach (mcdx_aspetto_tavolozza() as $c) {
        $v = strtolower(trim($in['colori'][$c['slug']] ?? ''));
        if (preg_match('/^#[0-9a-f]{6}$/', $v) && $v !== strtolower($c['color'])) $a['colori'][$c['slug']] = $v;
    }
    $font = mcdx_aspetto_font();
    foreach (mcdx_aspetto_zone() as $k => $d) {
        $v = strtolower(trim($in['zone'][$k] ?? ''));
        if (!empty($in['zone_on'][$k]) && preg_match('/^#[0-9a-f]{6}$/', $v)) $a['zone'][$k] = $v;
    }
    foreach (['testo', 'titoli'] as $k) {
        $v = $in['f_' . $k] ?? '';
        if ($v !== '' && isset($font[$v])) $a['f_' . $k] = $v;
    }
    update_option('mcdx_aspetto', $a);
    foreach (mcdx_aspetto_regolazioni() as $k => $r) {
        if (!isset($in['r'][$k]) || $in['r'][$k] === '') continue;
        $v = max((float) $r['min'], min((float) $r['max'], (float) $in['r'][$k]));
        if ($v == (float) $r['valore']) unset($tema['_r_' . $k]); else $tema['_r_' . $k] = $v;
    }
    update_option('mcdx_tema', $tema);
    wp_safe_redirect(admin_url('themes.php?page=mcdx-aspetto&fatto=salvato'));
    exit;
});

function mcdx_aspetto_pagina() {
    $a = mcdx_aspetto_salvato();
    $tema = get_option('mcdx_tema', []);
    $font = mcdx_aspetto_font();
    $url = add_query_arg('mcdx_anteprima', '1', home_url('/'));
    $e = 'esc_attr';
    ?>
<div class="wrap mcdx-aspetto">
  <h1>Aspetto MCDX</h1>
  <?php if (!empty($_GET['fatto'])) echo '<div class="notice notice-success is-dismissible"><p>' . ($_GET['fatto'] === 'ripristinato' ? 'Tornato ai valori del template.' : 'Salvato: il sito usa già i nuovi valori.') . '</p></div>'; ?>
  <p class="description">Colori, font e forme del sito. L'anteprima a destra cambia mentre scegli; il sito cambia quando salvi.
     Se il sito ha la copia statica, ripubblicala dopo il salvataggio.</p>
  <div class="mcdx-aspetto-griglia">
    <div class="mcdx-aspetto-sinistra">
    <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" class="mcdx-aspetto-scelte">
      <input type="hidden" name="action" value="mcdx_aspetto">
      <?php wp_nonce_field('mcdx-aspetto'); ?>

      <h2>Colori</h2>
      <?php foreach (mcdx_aspetto_tavolozza() as $c):
          $v = $a['colori'][$c['slug']] ?? $c['color']; ?>
        <label class="mcdx-riga">
          <input type="color" name="a[colori][<?php echo $e($c['slug']); ?>]" value="<?php echo $e(strtolower($v)); ?>"
                 data-var="--mcdx-c-<?php echo $e($c['slug']); ?>" data-orig="<?php echo $e(strtolower($c['color'])); ?>">
          <span><?php echo esc_html($c['name']); ?></span>
          <code><?php echo esc_html(strtolower($v)); ?></code>
        </label>
      <?php endforeach; ?>

      <h2>Font</h2>
      <?php foreach (['titoli' => 'Titoli', 'testo' => 'Testo'] as $k => $n): ?>
        <label class="mcdx-riga mcdx-colonna"><span><?php echo $n; ?></span>
          <select name="a[f_<?php echo $k; ?>]" data-vars="--mcdx-f-<?php echo $k; ?>,--font-<?php echo $k; ?>">
            <option value="">Come nel template</option>
            <?php foreach ($font as $v => $nome) echo '<option value="' . $e($v) . '"' . selected($a['f_' . $k] ?? '', $v, false) . ' style="font-family:' . $e($v) . '">' . esc_html($nome) . '</option>'; ?>
          </select>
        </label>
      <?php endforeach; ?>

      <h2>Sfondi</h2>
      <?php foreach (mcdx_aspetto_zone() as $k => $d): $on = !empty($a['zone'][$k]); $v = $a['zone'][$k] ?? ($k === 'sito_sfondo' || strpos($k, 'sfondo') ? '#ffffff' : '#141414'); ?>
        <label class="mcdx-riga mcdx-zona">
          <input type="color" name="a[zone][<?php echo $e($k); ?>]" value="<?php echo $e($v); ?>" data-zona="<?php echo $e($k); ?>" data-regola="<?php echo $e($d[1]); ?>">
          <span><?php echo esc_html($d[0]); ?></span>
          <span class="mcdx-zona-on"><input type="checkbox" name="a[zone_on][<?php echo $e($k); ?>]" value="1" <?php checked($on); ?>> cambia</span>
        </label>
      <?php endforeach; ?>
      <p class="description">Senza «cambia» resta come nel template. La testata trasparente sopra una foto diventa piena.</p>

      <?php $reg = mcdx_aspetto_regolazioni(); if ($reg): ?>
      <h2>Forme</h2>
      <?php foreach ($reg as $k => $r):
          $v = (is_array($tema) && isset($tema['_r_' . $k])) ? $tema['_r_' . $k] : $r['valore']; ?>
        <label class="mcdx-riga mcdx-colonna"><span><?php echo esc_html($r['etichetta']); ?>: <output><?php echo esc_html($v); ?></output></span>
          <input type="range" name="a[r][<?php echo $e($k); ?>]" min="<?php echo $e($r['min']); ?>" max="<?php echo $e($r['max']); ?>" step="<?php echo $e($r['passo']); ?>"
                 value="<?php echo $e($v); ?>" data-var="<?php echo $e($r['var']); ?>" data-unita="<?php echo $e($r['unita']); ?>">
          <small><?php echo esc_html($r['descrizione']); ?></small>
        </label>
      <?php endforeach; endif; ?>

      <p class="mcdx-pulsanti">
        <button class="button button-primary" type="submit">Salva</button>
        <button class="button" type="submit" name="ripristina" value="1" onclick="return confirm('Tornare a colori, font e forme del template?')">Ripristina il template</button>
      </p>
      <p class="description">Logo, social e contatti: <a href="<?php echo esc_url(admin_url('themes.php?page=mcdx-tema')); ?>">Impostazioni del tema</a>.</p>
    </form>
    <div class="mcdx-aspetto-scelte mcdx-font-carica" id="font">
      <h2>Caricare un font</h2>
      <?php $msg = ['ok' => 'Font caricato: ora è tra le scelte qui sopra.', 'tolto' => 'Font tolto.', 'manca' => 'Scrivi il nome e scegli il file.',
                    'formato' => 'Il file deve essere un font .woff2, .woff, .ttf o .otf (al massimo 5 MB).', 'errore' => 'Non è stato possibile salvare il file.'][$_GET['font'] ?? ''] ?? '';
            if ($msg) echo '<p class="mcdx-font-msg">' . esc_html($msg) . '</p>'; ?>
      <p class="description">Per un font che non è nel template, per esempio quello del marchio. Usa solo font che hai il diritto di usare sul web.</p>
      <?php foreach (mcdx_font_caricati() as $fc): ?>
        <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" class="mcdx-riga mcdx-font-voce">
          <input type="hidden" name="action" value="mcdx_font_togli"><input type="hidden" name="file" value="<?php echo esc_attr($fc['file']); ?>"><?php wp_nonce_field('mcdx-font'); ?>
          <span style="font-family:'<?php echo esc_attr($fc['nome']); ?>'"><?php echo esc_html($fc['nome'] . ' ' . ($fc['peso'] ?? 400)); ?></span>
          <button class="button-link" type="submit">Togli</button>
        </form>
      <?php endforeach; ?>
      <form method="post" enctype="multipart/form-data" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" class="mcdx-font-nuovo">
        <input type="hidden" name="action" value="mcdx_font_carica"><?php wp_nonce_field('mcdx-font'); ?>
        <label>Nome del font<input type="text" name="nome" placeholder="Glacial Indifference" required></label>
        <label>File<input type="file" name="file" accept=".woff2,.woff,.ttf,.otf" required></label>
        <label>Peso<select name="peso"><option value="400">normale (400)</option><option value="300">leggero (300)</option><option value="700">grassetto (700)</option></select></label>
        <label>Tipo<select name="generico"><option value="sans-serif">senza grazie</option><option value="serif">con grazie</option></select></label>
        <button class="button" type="submit">Carica</button>
      </form>
    </div>
    </div>
    <div class="mcdx-aspetto-anteprima">
      <div class="mcdx-schermi">
        <button type="button" class="button" data-largo="100%">Computer</button>
        <button type="button" class="button" data-largo="390px">Telefono</button>
      </div>
      <iframe id="mcdx-anteprima" src="<?php echo esc_url($url); ?>" title="Anteprima del sito"></iframe>
    </div>
  </div>
</div>
<style>
  .mcdx-aspetto-griglia { display: grid; grid-template-columns: minmax(260px, 340px) minmax(0, 1fr); gap: 24px; align-items: start; margin-top: 12px; }
  .mcdx-aspetto-scelte { background: #fff; border: 1px solid #dcdcde; border-radius: 8px; padding: 4px 18px 18px; }
  .mcdx-aspetto-sinistra { display: grid; gap: 16px; align-content: start; }
  .mcdx-font-nuovo { display: grid; gap: 8px; } .mcdx-font-nuovo label { display: grid; gap: 3px; font-size: 13px; }
  .mcdx-font-voce { grid-template-columns: 1fr auto; } .mcdx-font-msg { font-weight: 600; }
  .mcdx-zona .mcdx-zona-on { font-size: 12px; color: #646970; white-space: nowrap; }
  .mcdx-aspetto-scelte h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .06em; color: #646970; margin: 18px 0 8px; }
  .mcdx-riga { display: grid; grid-template-columns: 40px 1fr auto; gap: 10px; align-items: center; padding: 5px 0; }
  .mcdx-riga input[type=color] { width: 40px; height: 30px; padding: 0; border: 1px solid #c3c4c7; border-radius: 6px; background: none; cursor: pointer; }
  .mcdx-riga code { font-size: 11px; background: none; color: #646970; }
  .mcdx-colonna { grid-template-columns: 1fr; gap: 4px; }
  .mcdx-colonna select, .mcdx-colonna input[type=range] { width: 100%; max-width: none; }
  .mcdx-colonna small { color: #646970; }
  .mcdx-pulsanti { display: flex; gap: 8px; margin-top: 20px; }
  .mcdx-aspetto-anteprima { background: #f0f0f1; border: 1px solid #dcdcde; border-radius: 8px; padding: 10px; }
  .mcdx-schermi { display: flex; gap: 6px; margin-bottom: 8px; }
  #mcdx-anteprima { display: block; width: 100%; height: calc(100vh - 170px); min-height: 520px; border: 0; border-radius: 6px; background: #fff; margin-inline: auto; box-shadow: 0 1px 3px rgba(0,0,0,.08); }
  @media (max-width: 960px) { .mcdx-aspetto-griglia { grid-template-columns: 1fr; } }
</style>
<script>
(function () {
  var f = document.getElementById('mcdx-anteprima'), form = document.querySelector('.mcdx-aspetto-scelte');
  function radice() { try { return f.contentDocument && f.contentDocument.documentElement; } catch (e) { return null; } }
  function applica() {
    var r = radice(); if (!r) return;
    form.querySelectorAll('[data-var]').forEach(function (i) {
      r.style.setProperty(i.dataset.var, i.value + (i.dataset.unita || ''));
      if (i.type === 'color') i.parentNode.querySelector('code').textContent = i.value;
      if (i.type === 'range') i.parentNode.querySelector('output').textContent = i.value;
    });
    form.querySelectorAll('[data-vars]').forEach(function (s) {
      s.dataset.vars.split(',').forEach(function (v) { if (s.value) r.style.setProperty(v, s.value); else r.style.removeProperty(v); });
    });
    // sfondi: regole in un foglio di stile dell'anteprima (senza «cambia» resta il template)
    var d = f.contentDocument, st = d.getElementById('mcdx-anteprima-zone');
    if (!st) { st = d.createElement('style'); st.id = 'mcdx-anteprima-zone'; d.head.appendChild(st); }
    var css = '';
    form.querySelectorAll('[data-zona]').forEach(function (i) {
      var on = i.parentNode.querySelector('.mcdx-zona-on input').checked;
      if (on) css += i.dataset.regola.replace(/%s/g, i.value);
    });
    st.textContent = css;
    var vecchio = d.getElementById('mcdx-aspetto'); if (vecchio) vecchio.textContent = vecchio.textContent.replace(/html body[^}]*\}/g, '');
  }
  form.addEventListener('input', applica);
  form.addEventListener('change', applica);
  f.addEventListener('load', applica);   // anche dopo un clic su un link dell'anteprima
  document.querySelectorAll('.mcdx-schermi button').forEach(function (b) {
    b.addEventListener('click', function () { f.style.width = b.dataset.largo; });
  });
})();
</script>
<?php
}
