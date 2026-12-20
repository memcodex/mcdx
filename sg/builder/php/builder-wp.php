<?php
// MCDX Pages per WordPress: i mattoni del tema (sezioni) composti dal server
// Le pagine si compongono in Gutenberg con i blocchi «Sezioni del sito» (blocchi-wp.php); qui il motore comune
// e la lettura delle pagine salvate nel vecchio formato (_mcdx_builder), finché non vengono convertite in blocchi.
// https://mcdx.dev · Licenza MIT
if (!defined('ABSPATH')) exit;
require_once __DIR__ . '/motore.php';

function mcdx_builder_mattoni() {
    static $m = null;
    if ($m === null) {
        $d = json_decode((string) @file_get_contents(get_theme_file_path('builder/mattoni.json')), true);
        $m = [];
        foreach (($d['mattoni'] ?? []) as $x) $m[$x['id']] = $x;
    }
    return $m;
}

// testi del mattone video nella lingua del sito
function mcdx_builder_testi_video() {
    $f = get_theme_file_path('builder/lingue/' . sanitize_key(substr(get_locale(), 0, 2)) . '.json');
    $d = is_file($f) ? json_decode((string) file_get_contents($f), true) : [];
    return ['avviso' => $d['mcdx-video-consent'] ?? null, 'guarda' => $d['mcdx-video-watch'] ?? null, 'vuoto' => $d['mcdx-video-empty'] ?? null];
}

// copertina di un video YouTube/Vimeo: la prende il server una volta e la mette nella Libreria media,
// così il visitatore non contatta YouTube/Vimeo finché non preme play
function mcdx_builder_copertina_video($url) {
    $s = mcdx_sorgente_video($url);
    if ($s['tipo'] === 'file') return '';
    $chiave = '_mcdx_copertina_' . $s['tipo'] . '_' . $s['id'];
    $gia = get_posts(['post_type' => 'attachment', 'meta_key' => $chiave, 'fields' => 'ids', 'numberposts' => 1]);
    if ($gia) return wp_get_attachment_url($gia[0]);
    $img = '';
    if ($s['tipo'] === 'youtube') $img = 'https://i.ytimg.com/vi/' . $s['id'] . '/hqdefault.jpg';
    else {
        $r = wp_remote_get('https://vimeo.com/api/oembed.json?url=' . rawurlencode('https://vimeo.com/' . $s['id']), ['timeout' => 10]);
        $j = is_wp_error($r) ? null : json_decode(wp_remote_retrieve_body($r), true);
        $img = $j['thumbnail_url'] ?? '';
    }
    if (!$img) return '';
    require_once ABSPATH . 'wp-admin/includes/media.php'; require_once ABSPATH . 'wp-admin/includes/file.php'; require_once ABSPATH . 'wp-admin/includes/image.php';
    $tmp = download_url($img, 15);
    if (is_wp_error($tmp)) return '';
    $id = media_handle_sideload(['name' => $s['tipo'] . '-' . $s['id'] . '.jpg', 'tmp_name' => $tmp], 0);
    if (is_wp_error($id)) { @unlink($tmp); return ''; }
    update_post_meta($id, $chiave, 1);
    return wp_get_attachment_url($id);
}

// colori del tema per gli sfondi (mattoni.json), poi quelli di theme.json
function mcdx_builder_colori() {
    $d = json_decode((string) @file_get_contents(get_theme_file_path('builder/mattoni.json')), true);
    if (!empty($d['colori'])) return $d['colori'];
    $out = [];
    foreach ((array) (wp_get_global_settings(['color', 'palette', 'theme']) ?: []) as $c) if (!empty($c['color'])) $out[] = [$c['name'] ?? $c['color'], $c['color']];
    return array_slice($out, 0, 12);
}

function mcdx_builder_risolvi($v) {
    return (is_string($v) && strpos($v, 'tema:') === 0) ? get_theme_file_uri(substr($v, 5)) : $v;
}

// ---- articoli per i mattoni «dal sito»
function mcdx_builder_tipo() { return defined('MCDX_TIPO') && MCDX_TIPO ? MCDX_TIPO : 'post'; }   // le voci del sito (recensioni…) o gli articoli
function mcdx_builder_tassonomia() {   // le categorie degli articoli, o la prima tassonomia a categorie del tipo del sito
    $tipo = mcdx_builder_tipo();
    if (is_object_in_taxonomy($tipo, 'category')) return 'category';
    foreach (get_object_taxonomies($tipo, 'objects') as $t) if ($t->public && $t->hierarchical) return $t->name;
    foreach (get_object_taxonomies($tipo, 'objects') as $t) if ($t->public && $t->name !== 'post_tag' && $t->name !== 'post_format') return $t->name;
    return '';
}
function mcdx_builder_categorie() {   // per l'editor: [nome, slug]
    $tx = mcdx_builder_tassonomia();
    if (!$tx) return [];
    $out = [];
    foreach (get_terms(['taxonomy' => $tx, 'hide_empty' => false, 'number' => 200]) ?: [] as $t) if (!is_wp_error($t)) $out[] = [html_entity_decode($t->name, ENT_QUOTES, 'UTF-8') . ' (' . (int) $t->count . ')', $t->slug];
    return $out;
}
function mcdx_builder_lista_articoli() {   // per l'editor: [titolo, id], i più recenti
    $out = [];
    foreach (get_posts(['post_type' => mcdx_builder_tipo(), 'numberposts' => 150, 'post_status' => 'publish']) as $p)
        $out[] = [html_entity_decode(get_the_title($p), ENT_QUOTES, 'UTF-8') . ' · ' . get_the_date('d/m/Y', $p), (string) $p->ID];
    return $out;
}
function mcdx_builder_voce($p) {
    $tx = mcdx_builder_tassonomia();
    $cat = $tx ? get_the_terms($p->ID, $tx) : [];
    return [
            'titolo' => html_entity_decode(get_the_title($p), ENT_QUOTES, 'UTF-8'), 'link' => get_permalink($p), 'data' => get_the_date('', $p),
            'autore' => get_the_author_meta('display_name', $p->post_author), 'riassunto' => html_entity_decode(wp_strip_all_tags(get_the_excerpt($p)), ENT_QUOTES, 'UTF-8'),
            'sottotitolo' => function_exists('get_field') ? (string) get_field('sottotitolo', $p->ID) : (string) get_post_meta($p->ID, 'sottotitolo', true),
            'immagine' => (string) get_the_post_thumbnail_url($p, 'large'), 'categoria' => ($cat && !is_wp_error($cat)) ? $cat[0]->name : '',
            'lettura' => max(1, (int) round(str_word_count(wp_strip_all_tags($p->post_content)) / 200)) . ' min',
    ];
}
function mcdx_builder_articolo($id) {   // l'articolo scelto, o il più recente se non c'è (o non è più pubblicato)
    $p = $id ? get_post((int) $id) : null;
    if (!$p || $p->post_status !== 'publish' || $p->post_type !== mcdx_builder_tipo()) { $l = get_posts(['post_type' => mcdx_builder_tipo(), 'numberposts' => 1]); $p = $l ? $l[0] : null; }
    return $p ? mcdx_builder_voce($p) : null;
}
function mcdx_builder_articoli($quanti, $categoria = '') {
    $out = [];
    $q = ['post_type' => mcdx_builder_tipo(), 'numberposts' => max(1, min(24, (int) $quanti))];
    $tx = mcdx_builder_tassonomia();
    if ($categoria !== '' && $tx) $q['tax_query'] = [['taxonomy' => $tx, 'field' => 'slug', 'terms' => sanitize_title($categoria)]];
    foreach (get_posts($q) as $p) {
        $out[] = mcdx_builder_voce($p);
    }
    return $out;
}

// ---- sul sito: i mattoni composti dal server, nessuno script aggiunto
// contenuti esterni nel mattone HTML (mappe, video, widget): partono solo dopo un clic del visitatore
function mcdx_builder_esterni($html) {
    if (!preg_match('/<(iframe|script)\b/i', $html)) return $html;
    if (defined('MCDX_DATI_UE') && !MCDX_DATI_UE) return $html;
    $host = '';
    if (preg_match('/(?:src)=["\']https?:\/\/([^\/"\']+)/i', $html, $m)) $host = strtolower(preg_replace('/^www\./', '', $m[1]));
    $id = 'mcdx-est-' . substr(md5($html), 0, 8);
    return '<div class="mcdx-esterno" id="' . $id . '"><template>' . $html . '</template>'
        . '<div class="mcdx-esterno-avviso"><p>' . sprintf(esc_html__('Questo contenuto viene da %s, che può usare cookie e trasferire dati fuori dall\'UE.', 'mcdx'), $host ? esc_html($host) : esc_html__('un servizio esterno', 'mcdx')) . '</p>'
        . '<button type="button" onclick="(function(b){var c=b.closest(\'.mcdx-esterno\'),t=c.querySelector(\'template\'),f=document.createRange().createContextualFragment(t.innerHTML);c.replaceWith(f);})(this)">' . esc_html__('Mostra il contenuto', 'mcdx') . '</button></div></div>';
}

function mcdx_builder_contenuto($lista) {
    $mattoni = mcdx_builder_mattoni();
    $out = '';
    foreach ((array) $lista as $c) {
        $m = $mattoni[$c['type'] ?? ''] ?? null;
        if (!$m) continue;
        $p = array_merge($m['predefiniti'] ?? [], $c['props'] ?? []);
        $a = $p['aspetto'] ?? [];   // sfondo e spazi
        if ($m['tipo'] === 'html') {
            $codice = mcdx_builder_esterni((string) ($p['codice'] ?? ''));
            $out .= mcdx_aspetto($a, ($p['larghezza'] ?? '') === 'piena' ? $codice : '<div class="mcdx-codice mcdx-colonna">' . $codice . '</div>', 'mcdx_builder_risolvi');
            continue;
        }
        if ($m['tipo'] === 'video') { $out .= mcdx_aspetto($a, mcdx_video_html($p, 'mcdx_builder_risolvi', mcdx_builder_testi_video()), 'mcdx_builder_risolvi') . "\n"; continue; }
        if ($m['tipo'] === 'colonne') {   // mattoni dentro le colonne
            $c2 = mcdx_colonne_stile($p);
            $h = '<div class="' . $c2['cls'] . '" style="' . esc_attr($c2['style']) . '">';
            for ($i = 1; $i <= $c2['n']; $i++) $h .= '<div class="mcdx-colonne-cella">' . mcdx_builder_contenuto($p['col_' . $i] ?? []) . '</div>';
            $out .= mcdx_aspetto($a, $h . '</div>', 'mcdx_builder_risolvi') . "\n";
            continue;
        }
        if ($m['tipo'] === 'dal-sito') $p['articoli'] = mcdx_builder_articoli($p['quanti'] ?? 3, (string) ($p['categoria'] ?? ''));
        if ($m['tipo'] === 'evidenza') {
            $voce = mcdx_builder_articolo($p['articolo'] ?? '');
            if (!$voce) { $out .= current_user_can('edit_posts') && defined('REST_REQUEST') ? '<div class="mcdx-blocco-vuoto">' . esc_html__('Nessun articolo pubblicato.', 'mcdx') . '</div>' : ''; continue; }
            $p = array_merge($p, $voce, ['posizione' => in_array($p['posizione'] ?? '', ['sinistra', 'destra', 'sopra'], true) ? $p['posizione'] : 'sinistra']);
            $h = mcdx_componi($m['html'], $p, 'mcdx_builder_risolvi');
            if (defined('MCDX_CONTENITORE') && MCDX_CONTENITORE !== '')   // nel contenitore delle sezioni del template: stessi margini
                $h = '<div class="' . esc_attr(MCDX_CONTENITORE) . '">' . str_replace('class="mcdx-evidenza ', 'class="mcdx-evidenza mcdx-evidenza-dentro ', $h) . '</div>';
            $out .= mcdx_aspetto($a, $h, 'mcdx_builder_risolvi') . "\n";
            continue;
        }
        $p = mcdx_pulisci_ricchi($m['campi'] ?? [], $p);
        $p = mcdx_builder_kses($m['campi'] ?? [], $p);
        $out .= mcdx_aspetto($a, mcdx_componi($m['html'], $p, 'mcdx_builder_risolvi'), 'mcdx_builder_risolvi') . "\n";
    }
    return $out;
}

// testi formattati: solo l'HTML ammesso da WordPress, anche dentro gli elenchi
function mcdx_builder_kses($campi, $p) {
    foreach ((array) $campi as $f) {
        $n = $f['nome'] ?? '';
        if (($f['tipo'] ?? '') === 'ricco' && isset($p[$n])) $p[$n] = wp_kses_post((string) $p[$n]);
        if (($f['tipo'] ?? '') === 'elenco' && isset($p[$n]) && is_array($p[$n])) foreach ($p[$n] as $i => $x) $p[$n][$i] = mcdx_builder_kses($f['campi'] ?? [], (array) $x);
    }
    return $p;
}

function mcdx_builder_pagina($dati) { return mcdx_builder_contenuto($dati['content'] ?? []); }

add_filter('the_content', function ($html) {
    // solo il contenuto della pagina aperta: non i riassunti degli articoli elencati dentro la pagina stessa
    // (get_the_excerpt passa da the_content mentre get_the_ID() è ancora la pagina: rifarebbe la pagina all'infinito)
    static $dentro = false;
    if ($dentro || doing_filter('get_the_excerpt') || !is_singular() || !in_the_loop() || get_the_ID() !== get_queried_object_id()) return $html;
    if (get_page_template_slug(get_the_ID()) !== 'page-builder') return $html;
    $dati = json_decode((string) get_post_meta(get_the_ID(), '_mcdx_builder', true), true);
    if (!$dati) return $html;
    $dentro = true;
    $out = mcdx_builder_pagina($dati);
    $dentro = false;
    return $out;
}, 99);
