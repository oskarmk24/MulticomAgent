// The header of the demo pages, built to look like multicom.no's own header (checked 23.11.2026),
// so the widget is seen in its real surroundings. Local test page only; not published anywhere.
// The logo is Multicom's own, from the repo's assets/ folder (served by vite.config.ts).

const ikon = {
  sjekk: '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 12.5l5 5L20 6.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  bil: '<svg viewBox="0 0 28 24" width="26" height="22" aria-hidden="true"><path d="M2 6h14v10H2zM16 10h5l4 4v2h-9z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="7" cy="18" r="2.2" fill="#1b273a" stroke="currentColor" stroke-width="1.8"/><circle cx="20" cy="18" r="2.2" fill="#1b273a" stroke="currentColor" stroke-width="1.8"/></svg>',
  flagg: '<svg viewBox="0 0 22 16" width="26" height="19" aria-hidden="true"><rect width="22" height="16" rx="1.5" fill="#ba0c2f"/><path d="M6 0h4v16H6zM0 6h22v4H0z" fill="#fff"/><path d="M7 0h2v16H7zM0 7h22v2H0z" fill="#00205b"/></svg>',
  meny: '<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>',
  sok: '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.4"/><path d="M15.5 15.5L21 21" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg>',
  bruker: '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="10" r="3.4" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M5.8 18.6c1.4-2.4 3.6-3.6 6.2-3.6s4.8 1.2 6.2 3.6" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>',
  hjerte: '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path d="M12 20s-7.5-4.6-9-9.4C1.9 7 4.2 4 7.4 4c2 0 3.6 1.1 4.6 2.7C13 5.1 14.6 4 16.6 4c3.2 0 5.5 3 4.4 6.6C19.5 15.4 12 20 12 20z" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/></svg>',
  vogn: '<svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true"><path d="M2.5 4h2.6l2.4 11h11l2-8H6.3" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><path d="M9 11h9" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="9" cy="19" r="1.6" fill="currentColor"/><circle cx="17" cy="19" r="1.6" fill="currentColor"/></svg>',
  sol: '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  stjerne: '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M12 2.8l2.7 6.3 6.8.6-5.2 4.5 1.6 6.7L12 17.3l-5.9 3.6 1.6-6.7-5.2-4.5 6.8-.6z" fill="currentColor"/></svg>',
};

const stjerner = [1, 2, 3, 4, 5].map((i) => `<span class="tp-stjerne${i === 5 ? " tp-tom" : ""}">${ikon.stjerne}</span>`).join("");

const html = `
  <div class="toppstripe">
    <div class="ramme toppstripe-indre">
      <nav class="kundetype" aria-label="Kundetype">
        <a href="./produkt.html" class="aktiv" aria-current="page">Privat</a>
        <span class="skille" aria-hidden="true"></span>
        <a href="./produkt.html">Bedrift</a>
      </nav>
      <div class="trustpilot">
        <strong>Bra</strong>
        <span class="tp-stjerner" role="img" aria-label="4 av 5 stjerner">${stjerner}</span>
        <a href="#" class="tp-antall">15 609 anmeldelser på</a>
        <span class="tp-merke"><span class="tp-logo">${ikon.stjerne}</span>Trustpilot</span>
      </div>
      <button class="tema" type="button" aria-label="Bytt fargetema">${ikon.sol}</button>
    </div>
  </div>
  <div class="ramme logorad">
    <a class="logo" href="./handlevogn.html" aria-label="MULTICOM" data-logo></a>
    <ul class="fordeler">
      <li>${ikon.sjekk}Over 600.000 fornøyde kunder!</li>
      <li>${ikon.bil}Frakt fra 89,-</li>
      <li>${ikon.flagg}100% norsk nettbutikk</li>
    </ul>
  </div>
  <div class="ramme navrad">
    <nav aria-label="Produktmeny">
      <button class="produktmeny" type="button" aria-haspopup="menu" aria-expanded="false">
        <span class="produktmeny-knapp">${ikon.meny}</span><span class="produktmeny-tekst">Produkter</span>
      </button>
    </nav>
    <label class="sok">
      ${ikon.sok}
      <input type="search" placeholder="Søk blant 1 491 329 produkter" aria-label="Søk blant 1 491 329 produkter" />
    </label>
    <nav class="hovedlenker" aria-label="Hovedmeny">
      <a href="#" class="tekstlenke">Black Weeks</a>
      <a href="#" class="tekstlenke">Kundeservice</a>
      <a href="#" class="ikonlenke">${ikon.bruker}<span>Logg inn</span></a>
      <a href="#" class="ikonlenke" aria-label="Ønskeliste">${ikon.hjerte}</a>
      <a href="./handlevogn.html" class="ikonlenke vogn">${ikon.vogn}<span class="skjult">Handlevognen</span><span class="vogn-antall" data-vogn-antall></span><span class="vogn-sum" data-vogn-sum></span></a>
    </nav>
  </div>`;

const bunn = `
  <section class="nyhetsbrev-band" aria-labelledby="nyhetsbrev-tittel">
    <div class="ramme">
      <form class="nyhetsbrev" onsubmit="event.preventDefault()">
        <div>
          <p class="nyhetsbrev-tittel" id="nyhetsbrev-tittel">Ikke gå glipp av gode tilbud og nyheter!</p>
          <p>Meld deg på vårt nyhetsbrev og vært først ute med å motta våre beste tilbud!</p>
        </div>
        <label class="epost">
          <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M3.5 6.5l8.5 7 8.5-7" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>
          <input type="email" placeholder="Din e-post" aria-label="Din e-post" />
        </label>
        <button type="submit" class="send">Send</button>
      </form>
    </div>
  </section>
  <div class="ramme bunn-kolonner">
    <nav aria-labelledby="bunn-kundeservice"><h2 class="bunn-tittel" id="bunn-kundeservice">Kundeservice</h2>
      <ul><li><a href="#">Kontakt oss</a></li><li><a href="#">Kjøpsvilkår</a></li><li><a href="#">Betaling</a></li><li><a href="#">Retur</a></li><li><a href="#">Support</a></li></ul>
    </nav>
    <nav aria-labelledby="bunn-om"><h2 class="bunn-tittel" id="bunn-om">Om Multicom</h2>
      <ul><li><a href="#">Om oss</a></li><li><a href="#">Ledige stillinger</a></li><li><a href="#">Presseinformasjon</a></li></ul>
    </nav>
    <div><h2 class="bunn-tittel">Kontakt kundeservice</h2><p class="dempet">Testside for kjøpsveilederen, ikke multicom.no. Kontaktinformasjonen til Multicom står på multicom.no.</p></div>
  </div>`;

const topp = document.querySelector("[data-topp]");
if (topp) topp.innerHTML = html;
const bunnEl = document.querySelector("[data-bunn]");
if (bunnEl) bunnEl.innerHTML = bunn;
// On GitHub Pages a newsletter field that sends nothing could make a visitor think they signed up.
if (import.meta.env.MODE === "pages") bunnEl?.querySelector(".nyhetsbrev-band")?.remove();

// The logo file draws the word "multicom" in dark grey, made for light backgrounds. On the dark header
// multicom.no shows it light, so the SVG is put inline and the word takes the header's text colour.
// The swoosh keeps its own green and grey gradients.
const logo = document.querySelector("[data-logo]");
if (logo) {
  fetch("./merkevare/multicomLOGO.svg")
    .then((svar) => (svar.ok ? svar.text() : Promise.reject(svar.status)))
    .then((svg) => {
      logo.innerHTML = svg.replace(/(fill|stroke)="#6B6E71"/g, '$1="currentColor"');
      logo.querySelector("svg")?.setAttribute("aria-hidden", "true");
    })
    .catch(() => (logo.textContent = "multicom"));
}
