<?php
// MCDX Pages – motore dei segnaposto dei mattoni (uguale a sg/mcdx_mattoni.py)
// https://mcdx.dev · Licenza MIT
if (!defined('ABSPATH')) exit;

function mcdx_motore_analizza($s) {
    static $cache = [];
    if (isset($cache[$s])) return $cache[$s];
    $radice = [];
    $pila = [];
    $corrente = &$radice;
    $pos = 0;
    preg_match_all('/\{\{\{\s*([\w.]+)\s*\}\}\}|\{\{\s*([#^\/]?)\s*([\w.]+)\s*\}\}/', $s, $mm, PREG_SET_ORDER | PREG_OFFSET_CAPTURE);
    foreach ($mm as $m) {
        $ini = $m[0][1];
        if ($ini > $pos) $corrente[] = substr($s, $pos, $ini - $pos);
        $pos = $ini + strlen($m[0][0]);
        if (isset($m[1]) && $m[1][1] >= 0 && $m[1][0] !== '') {
            $corrente[] = ['t' => 'grezzo', 'n' => $m[1][0]];
        } elseif ($m[2][0] === '#' || $m[2][0] === '^') {
            $corrente[] = ['t' => $m[2][0] === '#' ? 'sezione' : 'inversa', 'n' => $m[3][0], 'figli' => []];
            $pila[] = &$corrente;
            $corrente = &$corrente[count($corrente) - 1]['figli'];
        } elseif ($m[2][0] === '/') {
            if ($pila) { $k = count($pila) - 1; $corrente = &$pila[$k]; unset($pila[$k]); $pila = array_values($pila); }
        } else {
            $corrente[] = ['t' => 'valore', 'n' => $m[3][0]];
        }
    }
    if ($pos < strlen($s)) $corrente[] = substr($s, $pos);
    unset($corrente);
    return $cache[$s] = $radice;
}

function mcdx_motore_vuoto($v) {
    return $v === null || $v === '' || $v === false || $v === 0 || (is_array($v) && !$v);
}

function mcdx_motore_cerca($nome, $contesti) {
    for ($i = count($contesti) - 1; $i >= 0; $i--) {
        if (is_array($contesti[$i]) && array_key_exists($nome, $contesti[$i])) return $contesti[$i][$nome];
    }
    return null;
}

function mcdx_componi($modello, $dati, $risolvi = null) {
    $risolvi = $risolvi ?: function ($v) { return $v; };
    $giro = function ($nodi, $contesti) use (&$giro, $risolvi) {
        $out = '';
        foreach ($nodi as $n) {
            if (is_string($n)) { $out .= $n; continue; }
            $v = mcdx_motore_cerca($n['n'], $contesti);
            if ($n['t'] === 'valore') $out .= $v === null ? '' : str_replace('&#039;', '&#x27;', htmlspecialchars((string) $risolvi(is_scalar($v) ? (string) $v : ''), ENT_QUOTES, 'UTF-8'));
            elseif ($n['t'] === 'grezzo') $out .= is_scalar($v) ? (string) $v : '';
            elseif ($n['t'] === 'sezione') {
                if (is_array($v) && ($v === [] || array_keys($v) === range(0, count($v) - 1))) { foreach ($v as $x) $out .= $giro($n['figli'], array_merge($contesti, [$x])); }
                elseif (!mcdx_motore_vuoto($v)) $out .= $giro($n['figli'], is_array($v) ? array_merge($contesti, [$v]) : $contesti);
            } elseif ($n['t'] === 'inversa' && mcdx_motore_vuoto($v)) $out .= $giro($n['figli'], $contesti);
        }
        return $out;
    };
    return mcdx_senza_link_vuoti($giro(mcdx_motore_analizza($modello), [$dati ?: []]));
}

// un link lasciato senza indirizzo (campo «… – indirizzo» vuoto) resta testo: niente link alla pagina stessa
function mcdx_senza_link_vuoti($html) {
    if (strpos($html, 'href=""') === false) return $html;
    return preg_replace('#<a\b([^>]*?)\s+href=""([^>]*)>((?:(?!</?a\b).)*)</a>#is', '<span$1$2>$3</span>', $html);
}

// ---- mattone video: file del sito, oppure YouTube/Vimeo caricati solo al clic
// sfondo e spazi di un mattone (campo «aspetto») e proporzioni delle colonne
function mcdx_aspetto($a, $html, $risolvi = null) {
    $a = is_array($a) ? $a : [];
    $colore = trim((string) ($a['colore'] ?? ''));
    if (!preg_match('/^(#[0-9a-f]{3,8}|rgba?\([\d.,\s%]+\)|var\(--[\w-]+\))$/i', $colore)) $colore = '';
    $img = !empty($a['immagine']) ? (string) ($risolvi ? $risolvi($a['immagine']) : $a['immagine']) : '';
    $spazio = in_array($a['spazio'] ?? '', ['piccolo', 'medio', 'grande'], true) ? $a['spazio'] : '';
    $chiaro = ($a['testo'] ?? '') === 'chiaro';
    // sfumatura (dal selettore di Gutenberg): solo linear/radial-gradient con colori, percentuali e gradi
    $grad = trim((string) ($a['gradiente'] ?? ''));
    if (!preg_match('/^(linear|radial)-gradient\([#\w\s.,%()-]+\)$/i', $grad) || substr_count($grad, '(') !== substr_count($grad, ')')) $grad = '';
    $velo = max(0, min(80, (int) ($a['velo'] ?? 0)));
    $pos = ['alto' => 'top', 'basso' => 'bottom'][$a['posizione'] ?? ''] ?? '';
    $fisso = !empty($a['fisso']);
    if ($colore === '' && $img === '' && $grad === '' && $spazio === '' && !$chiaro) return $html;
    $st = [];
    if ($colore !== '') $st[] = 'background-color:' . $colore;
    $strati = [];
    if ($img !== '' && $velo) $strati[] = 'linear-gradient(rgba(0,0,0,' . ($velo / 100) . '),rgba(0,0,0,' . ($velo / 100) . '))';
    if ($img !== '' && !preg_match('/[()\'"\\\\]/', $img)) $strati[] = 'url(' . $img . ')';
    elseif ($grad !== '') $strati[] = $grad;
    if ($strati) $st[] = 'background-image:' . implode(',', $strati);
    if ($img !== '' && $pos) $st[] = 'background-position:center ' . $pos;
    if ($img !== '' && $fisso) $st[] = 'background-attachment:fixed';
    $pieno = $colore !== '' || $img !== '' || $grad !== '';
    $cls = 'mcdx-sfondo' . ($pieno ? ' mcdx-sfondo-pieno' : '') . ($spazio ? ' mcdx-sp-' . $spazio : '') . ($chiaro ? ' mcdx-chiaro' : '');
    return '<div class="' . $cls . '"' . ($st ? ' style="' . htmlspecialchars(implode(';', $st), ENT_QUOTES, 'UTF-8') . '"' : '') . '>' . $html . '</div>';
}
function mcdx_colonne_stile($p) {
    $n = max(2, min(4, (int) ($p['colonne'] ?? 2)));
    $pr = ['1-2' => [1, 2], '2-1' => [2, 1], '1-3' => [1, 3], '3-1' => [3, 1], '1-2-1' => [1, 2, 1], '2-1-1' => [2, 1, 1], '1-1-2' => [1, 1, 2]][$p['proporzioni'] ?? ''] ?? null;
    $st = '--mcdx-n:' . $n;
    if ($pr && count($pr) === $n) $st .= ';--mcdx-cols:' . implode(' ', array_map(function ($x) { return 'minmax(0,' . $x . 'fr)'; }, $pr));
    $gap = ['piccolo' => '1rem', 'medio' => '2rem', 'grande' => '4rem'][$p['spazio'] ?? ''] ?? '';
    if ($gap) $st .= ';--mcdx-colonne-spazio:' . $gap;
    $al = ['centro' => 'center', 'basso' => 'end'][$p['allinea'] ?? ''] ?? '';
    if ($al) $st .= ';align-items:' . $al;
    return ['n' => $n, 'cls' => 'mcdx-colonne' . (($p['larghezza'] ?? '') === 'piena' ? ' mcdx-colonne-piene' : ''), 'style' => $st];
}

function mcdx_sorgente_video($url) {
    $u = trim((string) $url);
    if (preg_match('~(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([\w-]{11})~i', $u, $m))
        return ['tipo' => 'youtube', 'id' => $m[1], 'embed' => 'https://www.youtube-nocookie.com/embed/' . $m[1] . '?autoplay=1&rel=0', 'servizio' => 'YouTube'];
    if (preg_match('~vimeo\.com/(?:video/)?(\d+)~i', $u, $m))
        return ['tipo' => 'vimeo', 'id' => $m[1], 'embed' => 'https://player.vimeo.com/video/' . $m[1] . '?autoplay=1&dnt=1', 'servizio' => 'Vimeo'];
    return ['tipo' => 'file', 'url' => $u];
}

function mcdx_video_html($p, $risolvi, $testi = []) {
    $e = function ($v) { return str_replace('&#039;', '&#x27;', htmlspecialchars((string) $v, ENT_QUOTES, 'UTF-8')); };
    $s = mcdx_sorgente_video($risolvi($p['video'] ?? ''));
    $formati = ['16:9' => '16 / 9', '4:3' => '4 / 3', '1:1' => '1 / 1', '9:16' => '9 / 16'];
    $formato = $formati[$p['formato'] ?? ''] ?? '16 / 9';
    $copertina = !empty($p['copertina']) ? $risolvi($p['copertina']) : '';
    $titolo = (string) ($p['titolo'] ?? '');
    if ($s['tipo'] === 'file') {
        $dentro = $s['url'] !== ''
            ? '<video controls preload="none" playsinline src="' . $e($s['url']) . '"' . ($copertina ? ' poster="' . $e($copertina) . '"' : '') . ($titolo !== '' ? ' title="' . $e($titolo) . '"' : '') . '></video>'
            : '<div class="mcdx-video-vuoto">' . $e($testi['vuoto'] ?? 'Scegli un video') . '</div>';
    } else {
        $avviso = str_replace('{servizio}', $s['servizio'], $testi['avviso'] ?? "Il video si carica da {servizio} solo quando lo avvii: {servizio} può usare cookie e trasferire dati fuori dall'UE.");
        $avvia = "(function(b){var c=b.closest('.mcdx-video-cornice'),f=document.createElement('iframe');f.src=c.getAttribute('data-src');"
            . "f.title=c.getAttribute('data-titolo')||'Video';f.allow='autoplay; fullscreen; picture-in-picture';f.setAttribute('allowfullscreen','');c.replaceChildren(f);})(this)";
        $dentro = '<div class="mcdx-video-cornice" data-src="' . $e($s['embed']) . '" data-titolo="' . $e($titolo) . '">'
            . ($copertina ? '<img src="' . $e($copertina) . '" alt="" loading="lazy">' : '')
            . '<button type="button" class="mcdx-video-avvia" onclick="' . $avvia . '" aria-label="' . $e(($testi['guarda'] ?? 'Guarda il video') . ($titolo !== '' ? ': ' . $titolo : '')) . '"><span></span></button>'
            . '<p class="mcdx-video-avviso">' . $e($avviso) . '</p></div>';
    }
    return '<figure class="mcdx-video' . (($p['larghezza'] ?? '') === 'piena' ? '' : ' mcdx-colonna') . '" style="--mcdx-formato: ' . $formato . '">' . $dentro
        . (!empty($p['didascalia']) ? '<figcaption>' . $e($p['didascalia']) . '</figcaption>' : '') . '</figure>';
}

// testo formattato «in linea» (dentro un titolo): senza i <p> dell'editor; più paragrafi diventano righe
function mcdx_in_linea($v) {
    if (!is_string($v)) return $v;
    $v = preg_replace('~^<p>~i', '', trim($v));
    $v = preg_replace('~</p>$~i', '', $v);
    return preg_replace('~</p>\s*<p>~i', '<br>', $v);
}
function mcdx_pulisci_ricchi($campi, $p) {
    foreach ((array) $campi as $c) {
        $n = $c['nome'] ?? '';
        if (($c['tipo'] ?? '') === 'ricco' && !empty($c['in_linea']) && isset($p[$n]) && is_string($p[$n])) $p[$n] = mcdx_in_linea($p[$n]);
        if (($c['tipo'] ?? '') === 'elenco' && isset($p[$n]) && is_array($p[$n])) {
            foreach ($p[$n] as $i => $x) $p[$n][$i] = mcdx_pulisci_ricchi($c['campi'] ?? [], (array) $x);
        }
    }
    return $p;
}
