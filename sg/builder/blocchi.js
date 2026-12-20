/* MCDX Pages in Gutenberg: un blocco per ogni mattone del tema. Nessuna compilazione: usa i componenti di WordPress.
   I campi stanno nella barra laterale; l'anteprima nella pagina la disegna il server (come il sito pubblicato).
   https://mcdx.dev · Licenza MIT */
(function (wp, D) {
  if (!wp || !D) return;
  var el = wp.element.createElement, Fragment = wp.element.Fragment;
  var B = wp.blockEditor, C = wp.components, SSR = wp.serverSideRender;
  var __ = function (s) { return s; };

  function tema(v) { return (typeof v === "string" && v.indexOf("tema:") === 0) ? D.tema + "/" + v.slice(5) : v; }
  function copia(x) { return JSON.parse(JSON.stringify(x === undefined ? null : x)); }

  // scelta di un'immagine dalla libreria dei media (con l'anteprima e l'indirizzo modificabile)
  function campoImmagine(f, val, set) {
    return el("div", { className: "mcdx-campo-immagine", style: { marginBottom: "16px" } },
      el("p", { style: { margin: "0 0 6px", fontWeight: 500 } }, f.etichetta),
      val ? el("img", { src: tema(val), alt: "", style: { maxWidth: "100%", maxHeight: "120px", display: "block", marginBottom: "6px" } }) : null,
      el(B.MediaUploadCheck, null,
        el(B.MediaUpload, {
          allowedTypes: ["image"], onSelect: function (m) { set(m.url); },
          render: function (o) { return el(C.Button, { variant: "secondary", onClick: o.open }, val ? __("Cambia immagine") : __("Scegli immagine")); }
        })),
      val ? el(C.Button, { variant: "link", isDestructive: true, onClick: function () { set(""); }, style: { marginLeft: "8px" } }, __("Togli")) : null,
      (D.immagini || []).length ? el(C.Dropdown, {
        renderToggle: function (o) { return el(C.Button, { variant: "link", onClick: o.onToggle, style: { display: "block", marginTop: "6px" } }, __("Immagini del tema")); },
        renderContent: function (o) {
          return el("div", { style: { display: "grid", gridTemplateColumns: "repeat(3, 80px)", gap: "6px", padding: "8px", maxHeight: "320px", overflowY: "auto" } },
            D.immagini.map(function (v) {
              return el("button", { key: v, type: "button", title: v.slice(5), onClick: function () { set(v); o.onClose(); },
                style: { padding: 0, border: v === val ? "2px solid #3858e9" : "1px solid #ddd", borderRadius: "4px", background: "#f6f6f6", cursor: "pointer", height: "64px" } },
                el("img", { src: tema(v), alt: "", style: { width: "100%", height: "100%", objectFit: "contain", display: "block" } }));
            }));
        }
      }) : null);
  }

  // un campo nella barra laterale, secondo il suo tipo
  function campo(f, val, set, chiave) {
    var t = f.tipo, et = f.etichetta || f.nome;
    if (t === "immagine") return el(Fragment, { key: chiave }, campoImmagine(f, val, set));
    if (t === "elenco") return el(Fragment, { key: chiave }, campoElenco(f, val, set));
    if (t === "slot") return null;
    if (t === "scelta") return el(C.SelectControl, { key: chiave, label: et, value: val == null ? "" : String(val),
      options: (f.opzioni || []).map(function (o) { return { label: o[0], value: o[1] }; }), onChange: set, __nextHasNoMarginBottom: true });
    if (t === "categoria") return el(C.SelectControl, { key: chiave, label: et, value: val || "",
      options: [{ label: __("Tutte"), value: "" }].concat((D.categorie || []).map(function (o) { return { label: o[0], value: o[1] }; })),
      onChange: set, help: (D.categorie || []).length ? undefined : __("Il sito non ha ancora categorie."), __nextHasNoMarginBottom: true });
    if (t === "articolo") return el(C.ComboboxControl ? C.ComboboxControl : C.SelectControl, { key: chiave, label: et, value: val ? String(val) : "",
      options: [{ label: __("Il più recente"), value: "" }].concat((D.articoli || []).map(function (o) { return { label: o[0], value: o[1] }; })),
      onChange: function (x) { set(x || ""); }, help: __("Scrivi per cercare tra gli articoli pubblicati."), __nextHasNoMarginBottom: true });
    if (t === "numero") return el(C.TextControl, { key: chiave, label: et, type: "number", min: f.min, max: f.max,
      value: val == null ? "" : val, onChange: function (x) { set(x === "" ? "" : Number(x)); } });
    if (t === "ricco" || t === "testo_lungo" || t === "codice") return el(C.TextareaControl, { key: chiave, label: et, value: val || "",
      rows: t === "codice" ? 8 : 4, onChange: set, help: t === "ricco" ? __("Si possono usare grassetto, corsivo e link (HTML).") : undefined });
    return el(C.TextControl, { key: chiave, label: et, value: val == null ? "" : val, onChange: set,
      type: t === "link" ? "text" : "text", help: t === "link" ? __("Indirizzo: /pagina/, https://…, tel:…, mailto:…") : undefined });
  }

  // elenco (schede, domande, numeri…): voci da aggiungere, spostare e togliere
  function campoElenco(f, val, set) {
    var voci = Array.isArray(val) ? val : [];
    var nomeVoce = f.voce || __("Voce");
    function cambia(i, n, x) { var nv = copia(voci); nv[i] = Object.assign({}, nv[i]); nv[i][n] = x; set(nv); }
    function sposta(i, d) { var nv = copia(voci), x = nv.splice(i, 1)[0]; nv.splice(i + d, 0, x); set(nv); }
    function togli(i) { var nv = copia(voci); nv.splice(i, 1); set(nv); }
    function aggiungi() { var nv = copia(voci); nv.push(copia(voci.length ? voci[voci.length - 1] : (f.predefinito || [{}])[0] || {})); set(nv); }
    return el("div", { className: "mcdx-elenco", style: { marginBottom: "16px" } },
      el("p", { style: { margin: "0 0 6px", fontWeight: 600 } }, f.etichetta + " (" + voci.length + ")"),
      voci.map(function (v, i) {
        var titolo = nomeVoce + " " + (i + 1);
        var primo = (f.campi || []).filter(function (c) { return c.tipo !== "immagine" && v[c.nome]; })[0];
        if (primo) titolo += ": " + String(v[primo.nome]).replace(/<[^>]+>/g, "").slice(0, 30);
        return el(C.PanelBody, { key: i, title: titolo, initialOpen: false },
          (f.campi || []).map(function (c, k) { return campo(c, v[c.nome], function (x) { cambia(i, c.nome, x); }, k); }),
          el("div", { style: { display: "flex", gap: "8px", flexWrap: "wrap" } },
            el(C.Button, { variant: "secondary", disabled: i === 0, onClick: function () { sposta(i, -1); } }, __("Su")),
            el(C.Button, { variant: "secondary", disabled: i === voci.length - 1, onClick: function () { sposta(i, 1); } }, __("Giù")),
            el(C.Button, { variant: "secondary", isDestructive: true, onClick: function () { togli(i); } }, __("Togli"))));
      }),
      el(C.Button, { variant: "primary", onClick: aggiungi, style: { marginTop: "8px" } }, __("Aggiungi") + " " + nomeVoce.toLowerCase()));
  }

  var Grad = C.GradientPicker || C.__experimentalGradientPicker;
  // sfumature proposte: con i colori del sito, più una neutra
  function sfumature(colori) {
    var c = colori.map(function (x) { return x.color; }).filter(Boolean), out = [];
    if (c.length > 1) out.push({ name: __("Colori del sito"), gradient: "linear-gradient(135deg," + c[0] + " 0%," + c[1] + " 100%)", slug: "sito-1" });
    if (c.length > 2) out.push({ name: __("Colori del sito 2"), gradient: "linear-gradient(180deg," + c[1] + " 0%," + c[2] + " 100%)", slug: "sito-2" });
    out.push({ name: __("Grigio chiaro"), gradient: "linear-gradient(180deg,#ffffff 0%,#ececea 100%)", slug: "grigio" });
    out.push({ name: __("Notte"), gradient: "linear-gradient(135deg,#141414 0%,#3a3a37 100%)", slug: "notte" });
    return out;
  }

  // sfondo e spazi (come nel sito: classi mcdx-sfondo, mcdx-sp-*, mcdx-chiaro)
  function pannelloAspetto(a, setA) {
    function s(n, x) { var na = Object.assign({}, a); if (x === "" || x == null) delete na[n]; else na[n] = x; setA(na); }
    var colori = (D.colori || []).map(function (c) { return { name: c[0], color: c[1] }; });
    return el(C.PanelBody, { title: __("Sfondo e spazi"), initialOpen: false },
      el("p", { style: { margin: "0 0 6px", fontWeight: 500 } }, __("Colore di sfondo")),
      el(C.ColorPalette, { colors: colori, value: a.colore || undefined, enableAlpha: true, clearable: true,
        onChange: function (x) { s("colore", x || ""); } }),
      el("p", { style: { margin: "4px 0 12px", fontSize: "12px", color: "#757575" } },
        __("Per un colore qualsiasi tocca il riquadro grande: si apre il selettore (anche con trasparenza).")),
      Grad ? el("div", { style: { marginBottom: "14px" } },
        el("p", { style: { margin: "0 0 6px", fontWeight: 500 } }, __("Sfumatura")),
        el(Grad, { value: a.gradiente || undefined, gradients: sfumature(colori), clearable: true,
          onChange: function (x) { s("gradiente", x || ""); } })) : null,
      campoImmagine({ etichetta: __("Immagine di sfondo") }, a.immagine || "", function (x) { s("immagine", x); }),
      a.immagine ? el(C.RangeControl, { label: __("Velo scuro sull'immagine (%)"), value: +(a.velo || 0), min: 0, max: 80, step: 5,
        onChange: function (x) { s("velo", x ? String(x) : ""); }, help: __("Rende leggibile il testo chiaro sopra la foto.") }) : null,
      a.immagine ? el(C.SelectControl, { label: __("Parte dell'immagine da mostrare"), value: a.posizione || "",
        options: [{ label: __("Centro"), value: "" }, { label: __("Alto"), value: "alto" }, { label: __("Basso"), value: "basso" }],
        onChange: function (x) { s("posizione", x); } }) : null,
      a.immagine ? el(C.ToggleControl, { label: __("Immagine ferma mentre la pagina scorre"), checked: !!a.fisso,
        onChange: function (x) { s("fisso", x ? "1" : ""); } }) : null,
      el(C.SelectControl, { label: __("Spazio sopra e sotto"), value: a.spazio || "",
        options: [{ label: __("Come nel template"), value: "" }, { label: __("Piccolo"), value: "piccolo" },
                  { label: __("Medio"), value: "medio" }, { label: __("Grande"), value: "grande" }], onChange: function (x) { s("spazio", x); } }),
      el(C.ToggleControl, { label: __("Testo chiaro (per sfondi scuri)"), checked: a.testo === "chiaro",
        onChange: function (x) { s("testo", x ? "chiaro" : ""); } }));
  }

  (D.mattoni || []).forEach(function (m) {
    wp.blocks.registerBlockType(m.nome, {
      apiVersion: 3,
      title: m.titolo,
      category: "mcdx-sezioni",
      icon: m.tipo === "dal-sito" ? "list-view" : m.tipo === "evidenza" ? "star-filled" : (m.tipo === "html" ? "editor-code" : (m.tipo === "video" ? "video-alt3" : "layout")),
      description: m.categoria || undefined,
      keywords: ["mcdx", "sezione", "mattone"],
      attributes: { v: { type: "object", default: {} }, aspetto: { type: "object", default: {} } },
      supports: { html: false, customClassName: false },
      example: { attributes: { v: {}, aspetto: {} }, viewportWidth: 1200 },   // anteprima nell'elenco dei blocchi: il mattone con i testi del template
      edit: function (props) {
        var at = props.attributes;
        var v = Object.assign({}, m.predefiniti || {}, at.v || {});
        function set(n, x) { var nv = Object.assign({}, at.v || {}); nv[n] = x; props.setAttributes({ v: nv }); }
        var bp = B.useBlockProps();
        return el("div", bp,
          el(B.InspectorControls, null,
            el(C.PanelBody, { title: m.titolo, initialOpen: true },
              (m.campi || []).map(function (f, k) { return campo(f, v[f.nome], function (x) { set(f.nome, x); }, k); }),
              el(C.Button, { variant: "link", isDestructive: true, onClick: function () { props.setAttributes({ v: {} }); } },
                __("Rimetti i testi del template"))),
            pannelloAspetto(at.aspetto || {}, function (na) { props.setAttributes({ aspetto: na }); })),
          el(SSR, { block: m.nome, attributes: at, httpMethod: "POST",
            EmptyResponsePlaceholder: function () { return el("div", { className: "mcdx-blocco-vuoto" }, m.titolo); } }));
      },
      save: function () { return null; }   // la pagina la disegna il server
    });
  });
})(window.wp, window.mcdxBlocchi);
