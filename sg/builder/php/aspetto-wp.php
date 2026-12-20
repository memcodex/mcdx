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
    foreach (mcdx_font_libreria() as $f) { $v = '"' . $f['nome'] . '", ' . $f['generico']; if (!isset($out[$v])) $out[$v] = $f['nome'] . ' (Google Fonts / libreria)'; }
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
    return mcdx_font_caricati_css() . mcdx_font_libreria_css() . ($css ? ':root:root:root{' . wp_strip_all_tags($css) . '}' : '') . mcdx_aspetto_zone_css($a['zone'] ?? []) . mcdx_aspetto_testata_css();
}

// sfondi e colori del testo di sito, testata e piè di pagina (classi mcdx-testata e mcdx-piede-sito, messe dal generatore)
function mcdx_aspetto_zone() {
    return [
        'sito_sfondo'    => ['Sfondo del sito', 'html body{background-color:%s}'],
        'testata_sfondo' => ['Sfondo della testata', 'html body .mcdx-testata{background:%s}'],
        'testata_testo'  => ['Testo e menu della testata', 'html body .mcdx-testata,html body .mcdx-testata a,html body .mcdx-testata button{color:%s}'],
        'piede_sfondo'   => ['Sfondo del piè di pagina', 'html body .mcdx-piede-sito{background:%s}'],
        'piede_testo'    => ['Testo del piè di pagina', 'html body .mcdx-piede-sito,html body .mcdx-piede-sito a,html body .mcdx-piede-sito p{color:%s}'],
    ];
}
function mcdx_aspetto_zone_css($z) {
    $css = '';
    foreach (mcdx_aspetto_zone() as $k => $d) if (!empty($z[$k]) && preg_match('/^#[0-9a-f]{6}$/i', $z[$k])) $css .= sprintf($d[1], $z[$k]);
    return $css;
}

function mcdx_testata_reti() {   // icone: Simple Icons (CC0), email e telefono disegnate da MCDX
    return [
        'github' => ['GitHub', 'M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12'],
        'linkedin' => ['LinkedIn', 'M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45z'],
        'instagram' => ['Instagram', 'M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077'],
        'facebook' => ['Facebook', 'M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z'],
        'x' => ['X', 'M14.234 10.162 22.977 0h-2.072l-7.591 8.824L7.251 0H.258l9.168 13.343L.258 24H2.33l8.016-9.318L16.749 24h6.993zm-2.837 3.299-.929-1.329L3.076 1.56h3.182l5.965 8.532.929 1.329 7.754 11.09h-3.182z'],
        'youtube' => ['YouTube', 'M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z'],
        'tiktok' => ['TikTok', 'M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z'],
        'whatsapp' => ['WhatsApp', 'M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z'],
        'telegram' => ['Telegram', 'M11.944 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0a12 12 0 0 0-.056 0zm4.962 7.224c.1-.002.321.023.465.14a.506.506 0 0 1 .171.325c.016.093.036.306.02.472-.18 1.898-.962 6.502-1.36 8.627-.168.9-.499 1.201-.82 1.23-.696.065-1.225-.46-1.9-.902-1.056-.693-1.653-1.124-2.678-1.8-1.185-.78-.417-1.21.258-1.91.177-.184 3.247-2.977 3.307-3.23.007-.032.014-.15-.056-.212s-.174-.041-.249-.024c-.106.024-1.793 1.14-5.061 3.345-.48.33-.913.49-1.302.48-.428-.008-1.252-.241-1.865-.44-.752-.245-1.349-.374-1.297-.789.027-.216.325-.437.893-.663 3.498-1.524 5.83-2.529 6.998-3.014 3.332-1.386 4.025-1.627 4.476-1.635z'],
        'bluesky' => ['Bluesky', 'M5.202 2.857C7.954 4.922 10.913 9.11 12 11.358c1.087-2.247 4.046-6.436 6.798-8.501C20.783 1.366 24 .213 24 3.883c0 .732-.42 6.156-.667 7.037-.856 3.061-3.978 3.842-6.755 3.37 4.854.826 6.089 3.562 3.422 6.299-5.065 5.196-7.28-1.304-7.847-2.97-.104-.305-.152-.448-.153-.327 0-.121-.05.022-.153.327-.568 1.666-2.782 8.166-7.847 2.97-2.667-2.737-1.432-5.473 3.422-6.3-2.777.473-5.899-.308-6.755-3.369C.42 10.04 0 4.615 0 3.883c0-3.67 3.217-2.517 5.202-1.026'],
        'mastodon' => ['Mastodon', 'M23.268 5.313c-.35-2.578-2.617-4.61-5.304-5.004C17.51.242 15.792 0 11.813 0h-.03c-3.98 0-4.835.242-5.288.309C3.882.692 1.496 2.518.917 5.127.64 6.412.61 7.837.661 9.143c.074 1.874.088 3.745.26 5.611.118 1.24.325 2.47.62 3.68.55 2.237 2.777 4.098 4.96 4.857 2.336.792 4.849.923 7.256.38.265-.061.527-.132.786-.213.585-.184 1.27-.39 1.774-.753a.057.057 0 0 0 .023-.043v-1.809a.052.052 0 0 0-.02-.041.053.053 0 0 0-.046-.01 20.282 20.282 0 0 1-4.709.545c-2.73 0-3.463-1.284-3.674-1.818a5.593 5.593 0 0 1-.319-1.433.053.053 0 0 1 .066-.054c1.517.363 3.072.546 4.632.546.376 0 .75 0 1.125-.01 1.57-.044 3.224-.124 4.768-.422.038-.008.077-.015.11-.024 2.435-.464 4.753-1.92 4.989-5.604.008-.145.03-1.52.03-1.67.002-.512.167-3.63-.024-5.545zm-3.748 9.195h-2.561V8.29c0-1.309-.55-1.976-1.67-1.976-1.23 0-1.846.79-1.846 2.35v3.403h-2.546V8.663c0-1.56-.617-2.35-1.848-2.35-1.112 0-1.668.668-1.67 1.977v6.218H4.822V8.102c0-1.31.337-2.35 1.011-3.12.696-.77 1.608-1.164 2.74-1.164 1.311 0 2.302.5 2.962 1.498l.638 1.06.638-1.06c.66-.999 1.65-1.498 2.96-1.498 1.13 0 2.043.395 2.74 1.164.675.77 1.012 1.81 1.012 3.12z'],
        'threads' => ['Threads', 'M18.263 11.097c-.03-3.486-1.92-5.586-5.111-5.586-2.13 0-3.922.963-4.863 2.499l2.062 1.438c.535-.843 1.272-1.543 2.628-1.543 1.528 0 2.318.85 2.544 2.431a15 15 0 0 0-2.236-.173c-4.125 0-6.068 1.867-6.068 4.336s1.943 3.99 4.804 3.99c3.139 0 5.013-2.115 5.781-4.735.798.361 1.348 1.204 1.348 2.47 0 3.387-3.907 5.232-7.22 5.232-4.885 0-8.077-3.207-8.077-8.424 0-6.392 4.223-10.487 9.9-10.487 3.808 0 5.69 1.671 6.97 3.914l2.108-1.475C21.44 2.078 18.331 0 13.663 0 6.227 0 1.168 5.277 1.168 12.934c0 7 4.953 11.066 10.856 11.066 4.878 0 9.809-2.846 9.809-7.716 0-2.545-1.46-4.231-3.569-5.187m-6.33 4.855c-1.077 0-2.026-.512-2.026-1.453 0-1.483 1.822-1.934 3.606-1.934.678 0 1.34.045 1.927.173-.422 1.927-1.671 3.215-3.508 3.214Z'],
        'pinterest' => ['Pinterest', 'M12.017 0C5.396 0 .029 5.367.029 11.987c0 5.079 3.158 9.417 7.618 11.162-.105-.949-.199-2.403.041-3.439.219-.937 1.406-5.957 1.406-5.957s-.359-.72-.359-1.781c0-1.663.967-2.911 2.168-2.911 1.024 0 1.518.769 1.518 1.688 0 1.029-.653 2.567-.992 3.992-.285 1.193.6 2.165 1.775 2.165 2.128 0 3.768-2.245 3.768-5.487 0-2.861-2.063-4.869-5.008-4.869-3.41 0-5.409 2.562-5.409 5.199 0 1.033.394 2.143.889 2.741.099.12.112.225.085.345-.09.375-.293 1.199-.334 1.363-.053.225-.172.271-.401.165-1.495-.69-2.433-2.878-2.433-4.646 0-3.776 2.748-7.252 7.92-7.252 4.158 0 7.392 2.967 7.392 6.923 0 4.135-2.607 7.462-6.233 7.462-1.214 0-2.354-.629-2.758-1.379l-.749 2.848c-.269 1.045-1.004 2.352-1.498 3.146 1.123.345 2.306.535 3.55.535 6.607 0 11.985-5.365 11.985-11.987C23.97 5.39 18.592.026 11.985.026L12.017 0z'],
        'email' => ['Email', 'M3 5h18a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zm1 2.2V17h16V7.2l-8 5.3-8-5.3zM5.6 7l6.4 4.3L18.4 7H5.6z'],
        'telefono' => ['Telefono', 'M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25c1.1.37 2.3.57 3.6.57a1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1L6.6 10.8z'],
    ];
}

// testata: trasparente sopra la prima sezione (piena quando si scorre) e icone accanto al menu
function mcdx_aspetto_testata() {
    $a = mcdx_aspetto_salvato();
    $t = is_array($a['testata'] ?? null) ? $a['testata'] : [];
    return ['trasparente' => in_array($t['trasparente'] ?? '', ['home', 'tutte'], true) ? $t['trasparente'] : '',
            'icone' => array_filter((array) ($t['icone'] ?? []), 'strlen')];
}
function mcdx_aspetto_testata_css() {
    $t = mcdx_aspetto_testata();
    $css = '';
    if ($t['icone']) {
        $css .= '.mcdx-icone-testata{display:flex;align-items:center;gap:.85rem;margin-inline-start:1.25rem}'
              . '.mcdx-icone-testata a{display:inline-flex;color:inherit;opacity:.8;transition:opacity .2s}.mcdx-icone-testata a:hover{opacity:1}'
              . '.mcdx-icone-testata svg{width:18px;height:18px;fill:currentColor;display:block}'
              . '.mcdx-testata:has(.mcdx-icone-testata) > .contenitore,.mcdx-testata:has(.mcdx-icone-testata){justify-content:flex-start}'
              . '.mcdx-testata:has(.mcdx-icone-testata) nav{margin-inline-start:auto}'
              . '@media (max-width:720px){.mcdx-testata .mcdx-icone-testata{order:2;margin-inline-start:auto}.mcdx-testata .mcdx-menu-apri{order:3}.mcdx-testata nav{order:4}}';
    }
    if ($t['trasparente']) {
        $b = $t['trasparente'] === 'home' ? 'html body.home' : 'html body';
        // resta al suo posto (sticky), ma la prima sezione le scorre sotto: margine negativo pari alla sua altezza
        $css .= $b . ' .mcdx-testata{position:sticky;top:0;z-index:50;margin-bottom:calc(-1 * var(--mcdx-h-testata,64px));background:transparent!important;'
              . 'backdrop-filter:none;-webkit-backdrop-filter:none;border-bottom-color:transparent;box-shadow:none;transition:background-color .25s,border-color .25s}'
              . $b . ' .mcdx-testata.mcdx-scorsa{background:var(--mcdx-testata-piena,var(--sfondo,#fff))!important;border-bottom-color:var(--bordo-colore,rgba(0,0,0,.1))}'
              . 'html body.admin-bar .mcdx-testata{top:var(--wp-admin--admin-bar--height,0px)}';
        $z = mcdx_aspetto_salvato()['zone']['testata_sfondo'] ?? '';
        if (preg_match('/^#[0-9a-f]{6}$/i', $z)) $css .= ':root{--mcdx-testata-piena:' . $z . '}';
    }
    return $css;
}
function mcdx_aspetto_icone_html() {
    $t = mcdx_aspetto_testata();
    if (!$t['icone']) return '';
    $reti = mcdx_testata_reti();
    $h = '<div class="mcdx-icone-testata">';
    foreach ($t['icone'] as $k => $u) {
        if (!isset($reti[$k])) continue;
        $href = $k === 'email' ? 'mailto:' . antispambot($u) : ($k === 'telefono' ? 'tel:' . preg_replace('/[^\d+]/', '', $u) : esc_url($u));
        $est = in_array($k, ['email', 'telefono'], true) ? '' : ' target="_blank" rel="noopener"';
        $h .= '<a href="' . $href . '" aria-label="' . esc_attr($reti[$k][0]) . '"' . $est . '><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' . esc_attr($reti[$k][1]) . '"/></svg></a>';
    }
    return $h . '</div>';
}
// le icone nella testata: dopo il menu (o prima della chiusura della testata)
add_filter('render_block_core/template-part', function ($html, $b) {
    if (($b['attrs']['slug'] ?? '') !== 'header' || strpos($html, 'mcdx-testata') === false) return $html;
    $ic = mcdx_aspetto_icone_html();
    if ($ic === '') return $html;
    $p = strpos($html, '</nav>');
    if ($p !== false) return substr_replace($html, '</nav>' . $ic, $p, 6);
    $p = strrpos($html, '</header>');
    return $p !== false ? substr_replace($html, $ic . '</header>', $p, 9) : $html;
}, 10, 2);
add_action('wp_footer', function () {
    if (!mcdx_aspetto_testata()['trasparente']) return;
    echo "<script>(function(){var t=document.querySelector('.mcdx-testata');if(!t)return;var r=document.documentElement;"
       . "function m(){r.style.setProperty('--mcdx-h-testata',t.offsetHeight+'px')}function s(){t.classList.toggle('mcdx-scorsa',window.scrollY>10||t.classList.contains('menu-aperto'))}"
       . "m();s();addEventListener('resize',m);addEventListener('scroll',s,{passive:true});t.addEventListener('click',function(){setTimeout(s,0)})})();</script>\n";
}, 50);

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
// font della libreria di WordPress (Editor → Stili → Tipografia → Gestisci i font, anche "Installa da Google Fonts"):
// WordPress li copia in uploads/fonts; qui diventano scelte di Aspetto MCDX, con il loro @font-face (serviti dal sito)
function mcdx_font_libreria() {
    static $l = null;
    if ($l !== null) return $l;
    $l = [];
    if (!post_type_exists('wp_font_family')) return $l;
    foreach (get_posts(['post_type' => 'wp_font_family', 'post_status' => 'publish', 'numberposts' => 50, 'orderby' => 'title', 'order' => 'ASC']) as $p) {
        $d = json_decode($p->post_content, true) ?: [];
        $nome = trim((string) ($p->post_title ?: ($d['name'] ?? '')));
        if ($nome === '') continue;
        $gen = preg_match('/\bserif\b/', (string) ($d['fontFamily'] ?? '')) && !preg_match('/sans-serif/', (string) ($d['fontFamily'] ?? '')) ? 'serif' : 'sans-serif';
        $facce = [];
        foreach (get_posts(['post_type' => 'wp_font_face', 'post_parent' => $p->ID, 'post_status' => 'publish', 'numberposts' => 30]) as $ff) {
            $x = json_decode($ff->post_content, true) ?: [];
            $src = is_array($x['src'] ?? null) ? reset($x['src']) : ($x['src'] ?? '');
            if ($src) $facce[] = ['src' => $src, 'peso' => (string) ($x['fontWeight'] ?? '400'), 'stile' => ($x['fontStyle'] ?? 'normal') === 'italic' ? 'italic' : 'normal'];
        }
        if ($facce) $l[] = ['nome' => str_replace(['"', '\\', '<'], '', $nome), 'generico' => $gen, 'facce' => $facce];
    }
    return $l;
}
function mcdx_font_libreria_css() {
    $fmt = ['woff2' => 'woff2', 'woff' => 'woff', 'ttf' => 'truetype', 'otf' => 'opentype'];
    $css = '';
    foreach (mcdx_font_libreria() as $f) foreach ($f['facce'] as $c) {
        $ext = strtolower(pathinfo(wp_parse_url($c['src'], PHP_URL_PATH) ?: '', PATHINFO_EXTENSION));
        $peso = preg_replace('/[^0-9 ]/', '', $c['peso']) ?: '400';
        $css .= '@font-face{font-family:"' . $f['nome'] . '";src:url("' . esc_url($c['src']) . '") format("' . ($fmt[$ext] ?? 'woff2') . '");'
              . 'font-weight:' . $peso . ';font-style:' . $c['stile'] . ';font-display:swap}';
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
    $tr = $in['testata']['trasparente'] ?? '';
    $a['testata'] = ['trasparente' => in_array($tr, ['home', 'tutte'], true) ? $tr : '', 'icone' => []];
    foreach (mcdx_testata_reti() as $k => $d) {
        $v = trim((string) ($in['testata']['icone'][$k] ?? ''));
        if ($v === '') continue;
        if ($k === 'email') $v = sanitize_email($v);
        elseif ($k === 'telefono') $v = preg_replace('/[^\d+ ]/', '', $v);
        else $v = esc_url_raw($v);
        if ($v !== '') $a['testata']['icone'][$k] = $v;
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

      <?php $ts = mcdx_aspetto_testata(); ?>
      <h2>Testata</h2>
      <label class="mcdx-riga mcdx-colonna"><span>Trasparente sopra la prima sezione</span>
        <select name="a[testata][trasparente]">
          <option value="">No, come nel template</option>
          <option value="home" <?php selected($ts['trasparente'], 'home'); ?>>Solo nella home</option>
          <option value="tutte" <?php selected($ts['trasparente'], 'tutte'); ?>>In tutte le pagine</option>
        </select>
        <small>Quando si scorre torna piena (con lo «Sfondo della testata», se scelto). Rende meglio con una prima sezione con sfondo o immagine. Si vede nel sito dopo il salvataggio.</small>
      </label>
      <details class="mcdx-icone-scelte"<?php echo $ts['icone'] ? ' open' : ''; ?>>
        <summary>Icone accanto al menu<?php echo $ts['icone'] ? ' (' . count($ts['icone']) . ')' : ''; ?></summary>
        <?php foreach (mcdx_testata_reti() as $k => $d): ?>
          <label class="mcdx-riga mcdx-icona">
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="<?php echo $e($d[1]); ?>"/></svg>
            <input type="text" name="a[testata][icone][<?php echo $e($k); ?>]" value="<?php echo $e($ts['icone'][$k] ?? ''); ?>"
                   placeholder="<?php echo $e($k === 'email' ? 'Email' : ($k === 'telefono' ? 'Telefono' : $d[0] . ': indirizzo')); ?>">
          </label>
        <?php endforeach; ?>
        <small>Vuoto: l'icona non compare. Si vedono nel sito dopo il salvataggio.</small>
      </details>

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
  .mcdx-icone-scelte summary { cursor: pointer; padding: 6px 0; font-weight: 600; }
  .mcdx-icona { grid-template-columns: 22px 1fr; } .mcdx-icona input { width: 100%; } .mcdx-icone-scelte small { color: #646970; }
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
