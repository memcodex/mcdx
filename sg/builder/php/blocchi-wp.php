<?php
// MCDX Pages in Gutenberg: ogni mattone del tema è un blocco dell'editor di WordPress (categoria «Sezioni del sito»).
// Nessuna app da compilare: lo script usa i componenti che WordPress carica già; la pagina la disegna motore.php,
// come il sito pubblicato e la copia statica. https://mcdx.dev · Licenza MIT
if (!defined('ABSPATH')) exit;
require_once __DIR__ . '/builder-wp.php';

// spazio dei nomi proprio: il tema usa già mcdx/parte, mcdx/testo… e lo script «mcdx-blocchi»
function mcdx_blocco_nome($id) { return 'mcdx-sezione/' . trim(preg_replace('/[^a-z0-9-]+/', '-', strtolower((string) $id)), '-'); }

// i mattoni che diventano blocchi: le colonne no (Gutenberg ha già le sue, e dentro ci vanno i nostri blocchi)
function mcdx_blocchi_mattoni() {
    return array_filter(mcdx_builder_mattoni(), function ($m) { return ($m['tipo'] ?? '') !== 'colonne'; });
}

// una pagina con le sezioni del sito usa il modello a tutta larghezza (page-builder):
// nel modello «pagina» del template finirebbero dentro la colonna del testo, strette e affiancate
function mcdx_ha_sezioni($post = null) {
    $post = get_post($post);
    return $post && strpos((string) $post->post_content, '<!-- wp:mcdx-sezione/') !== false;
}
// vale anche per articoli e voci (recensioni…): con le sezioni la scheda a colonne non c'entra più
foreach (['page_template_hierarchy', 'single_template_hierarchy'] as $gancio) {
    add_filter($gancio, function ($modelli) {
        $id = get_queried_object_id();
        if ($id && get_page_template_slug($id) === '' && mcdx_ha_sezioni($id)) array_unshift($modelli, 'page-builder.php');
        return $modelli;
    });
}

add_filter('block_categories_all', function ($cat) {
    return array_merge([['slug' => 'mcdx-sezioni', 'title' => __('Sezioni del sito', 'mcdx'), 'icon' => null]], $cat);
});

add_action('init', function () {
    if (!function_exists('register_block_type')) return;
    $ver = defined('MCDX_BUILDER_VERSIONE') ? MCDX_BUILDER_VERSIONE : '1';
    wp_register_script('mcdx-sezioni', get_theme_file_uri('builder/blocchi.js'),
        ['wp-blocks', 'wp-element', 'wp-block-editor', 'wp-components', 'wp-server-side-render', 'wp-i18n'], $ver, true);
    foreach (mcdx_blocchi_mattoni() as $id => $m) {
        register_block_type(mcdx_blocco_nome($id), [
            'api_version' => 3,
            'editor_script' => 'mcdx-sezioni',
            'attributes' => [
                'v' => ['type' => 'object', 'default' => (object) []],         // i valori dei campi (mancanti = quelli del template)
                'aspetto' => ['type' => 'object', 'default' => (object) []],   // sfondo e spazi
            ],
            'render_callback' => function ($a, $contenuto = '', $blocco = null) use ($id, $m) {
                $p = is_array($a['v'] ?? null) ? $a['v'] : [];
                $p['aspetto'] = is_array($a['aspetto'] ?? null) ? $a['aspetto'] : [];
                if (($m['tipo'] ?? '') === 'html') {   // codice libero: solo se chi ha scritto la pagina può usarlo
                    $autore = (int) get_post_field('post_author', get_the_ID());
                    if (!$autore || !user_can($autore, 'unfiltered_html')) $p['codice'] = wp_kses_post((string) ($p['codice'] ?? ''));
                }
                return mcdx_builder_contenuto([['type' => $id, 'props' => $p]]);
            },
        ]);
    }
});

// i dati dei mattoni per l'editor (senza l'HTML del modello: lo disegna il server)
add_action('enqueue_block_editor_assets', function () {
    $lista = [];
    foreach (mcdx_blocchi_mattoni() as $id => $m) {
        if (($m['tipo'] ?? '') === 'html' && !current_user_can('unfiltered_html')) continue;
        $lista[] = ['nome' => mcdx_blocco_nome($id), 'titolo' => $m['nome'] ?? $id, 'tipo' => $m['tipo'] ?? 'statico',
                    'categoria' => $m['categoria'] ?? '', 'campi' => $m['campi'] ?? [], 'predefiniti' => $m['predefiniti'] ?? []];
    }
    // immagini nei file del tema (quelle del template): si scelgono come «tema:percorso», senza passare dai media
    $dir = get_theme_file_path();
    $img = [];
    foreach (['immagini', 'images', 'img', 'assets/img', 'assets/images', 'assets'] as $c) {
        foreach (glob($dir . '/' . $c . '/*.{svg,png,jpg,jpeg,webp,gif,avif}', GLOB_BRACE) ?: [] as $f) $img[] = 'tema:' . $c . '/' . basename($f);
    }
    $dati = ['mattoni' => $lista, 'colori' => mcdx_builder_colori(), 'tema' => get_theme_file_uri(), 'immagini' => array_values(array_unique($img)),
             'categorie' => mcdx_builder_categorie(), 'articoli' => mcdx_builder_lista_articoli()];
    wp_add_inline_script('mcdx-sezioni', 'window.mcdxBlocchi = ' . wp_json_encode($dati) . ';', 'before');
    // nell'anteprima i link non portano via dall'editor
    wp_add_inline_style('wp-edit-blocks', '[data-type^="mcdx-sezione/"] a{pointer-events:none}.mcdx-blocco-vuoto{padding:2rem;border:1px dashed #ccc;text-align:center}');
});


// ---- pagine salvate nel vecchio formato (_mcdx_builder) → blocchi di Gutenberg
// I dati delle pagine composte (_mcdx_builder) diventano blocchi «Sezioni del sito» nel contenuto della pagina, modificabili
// in Gutenberg. I dati originali restano in _mcdx_builder_originale (per sicurezza); le colonne, che non
// hanno un blocco, diventano un blocco «Codice HTML» con il loro HTML.
function mcdx_dati_a_blocchi($dati) {
    $mattoni = mcdx_blocchi_mattoni();
    $out = [];
    foreach ((array) ($dati['content'] ?? []) as $it) {
        $tipo = (string) ($it['type'] ?? '');
        $p = is_array($it['props'] ?? null) ? $it['props'] : [];
        $asp = is_array($p['aspetto'] ?? null) ? array_filter($p['aspetto'], function ($x) { return $x !== '' && $x !== null; }) : [];
        unset($p['id'], $p['aspetto']);
        if (isset($mattoni[$tipo])) {
            $attrs = ['v' => (object) $p];
            if ($asp) $attrs['aspetto'] = (object) $asp;
            $out[] = serialize_block(['blockName' => mcdx_blocco_nome($tipo), 'attrs' => $attrs, 'innerBlocks' => [], 'innerHTML' => '', 'innerContent' => []]);
        } elseif ($tipo !== '' && isset($mattoni['html'])) {
            $html = mcdx_builder_contenuto([$it]);
            $out[] = serialize_block(['blockName' => mcdx_blocco_nome('html'), 'attrs' => ['v' => (object) ['codice' => $html, 'larghezza' => 'piena']],
                                      'innerBlocks' => [], 'innerHTML' => '', 'innerContent' => []]);
        }
    }
    return implode("\n\n", $out);
}

function mcdx_converti_sezioni($id) {
    $json = (string) get_post_meta($id, '_mcdx_builder', true);
    $dati = $json !== '' ? json_decode($json, true) : null;
    if (!is_array($dati) || empty($dati['content'])) return false;
    $blocchi = mcdx_dati_a_blocchi($dati);
    if ($blocchi === '') return false;
    $prima = (string) get_post_field('post_content', $id);
    if (trim($prima) !== '') update_post_meta($id, '_mcdx_contenuto_prima', wp_slash($prima));
    $kses = has_filter('content_save_pre', 'wp_filter_post_kses');
    if ($kses) kses_remove_filters();   // gli attributi dei blocchi (HTML dei campi) vanno salvati così come sono
    wp_update_post(['ID' => $id, 'post_content' => wp_slash($blocchi)]);
    if ($kses) kses_init_filters();
    update_post_meta($id, '_mcdx_builder_originale', wp_slash($json));
    delete_post_meta($id, '_mcdx_builder');
    return true;
}

// pagine ancora nel vecchio formato: si convertono quando le apre l'editor (e da mcdx push, in installa-wp.php)
add_action('load-post.php', function () {
    $id = (int) ($_GET['post'] ?? 0);
    if ($id && current_user_can('edit_post', $id) && get_post_meta($id, '_mcdx_builder', true) !== '') mcdx_converti_sezioni($id);
});
