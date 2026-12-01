// Vinmonopolet price collection. Paste into the browser console (F12 → Console)
// while a page on https://www.vinmonopolet.no is open. Paste the contents of
// data/vm_brands.json first, as:  window.VMB = [...];  then paste this file.
// Takes about an hour (one search per brand, 0.7 s apart). Progress is saved
// in the page's localStorage every minute, so a reload can resume.
// When it prints "done", the TSV for data/vinmonopolet.tsv is on the clipboard
// (Chrome/Edge/Firefox console `copy()`), or run  copy(vmTSV())  again.
(async () => {
  if (!window.VMB) { console.error("Paste window.VMB = [...] from data/vm_brands.json first"); return; }
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  let VM = {}; try { VM = JSON.parse(localStorage.vmdata || "{}") } catch (e) {}
  let j = +(localStorage.vmj || 0); if (j >= VMB.length) { j = 0; VM = {}; }
  window.vmTSV = () => Object.values(VM).filter(r => r[5] !== "" && r[5] != null)
    .sort((a, b) => a[0] - b[0]).map(r => r.map(x => String(x).replace(/[\t\n]/g, " ")).join("\t")).join("\n") + "\n";
  for (; j < VMB.length; j++) {
    for (let page = 0; page < 2; page++) {
      const r = await fetch(`/vmpws/v2/vmp/search?fields=FULL&pageSize=24&query=${encodeURIComponent(VMB[j])}:relevance&currentPage=${page}&searchTypes=product`);
      if (r.status === 429) { await sleep(30000); page--; continue; }
      if (!r.ok) break;
      const d = await r.json(), res = d.productSearchResult || d;
      for (const p of res.products || [])
        VM[p.code] = [p.code, (p.main_category || {}).code || "", p.name, Math.round(((p.volume || {}).value || 0) * 10),
                      (p.alcohol || {}).value ?? "", (p.price || {}).value ?? "", p.url || ""];
      await sleep(700);
      if (!(res.pagination || {}).totalPages || page + 1 >= res.pagination.totalPages) break;
    }
    if (j % 20 === 0) { try { localStorage.vmdata = JSON.stringify(VM); localStorage.vmj = j } catch (e) {} console.log(`${j}/${VMB.length} brands, ${Object.keys(VM).length} products`); }
  }
  try { localStorage.vmdata = JSON.stringify(VM); localStorage.vmj = VMB.length } catch (e) {}
  try { copy(vmTSV()) } catch (e) {}
  console.log("done:", Object.keys(VM).length, "products. TSV copied; paste into data/vinmonopolet.tsv");
})();
