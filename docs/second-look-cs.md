# Second Look – technický přehled

Second Look pomáhá námořnímu analytikovi rozhodnout, kterou stopu možné ropné
skvrny prověřit. Radar zachytí útvar na hladině, AIS zaznamenává průjezdy lodí
a model proudu ukazuje, kam by se hypotetický únik mohl mezitím posunout.

Popis atlasu vychází z revize [40549a4](https://github.com/radys-s/cassini-hackathon/tree/40549a4).
Pipeline je samostatná vrstva v [PR #33](https://github.com/radys-s/cassini-hackathon/pull/33).

## Architektura

| Vrstva | Co dělá |
|---|---|
| Sentinel‑1 a SkyTruth Cerulean | Dodají detekci možné skvrny, její geometrii a čas radarového snímku. |
| AIS | Dodá časované polohy lodí. Norská data pocházejí z Kystdatahuset. |
| Python přes `uv` | Připraví trasy, spočítá skóre, případně modeluje drift a uloží výstupy do JSON. Mezivýsledky žijí v `data/`. |
| Build | `scripts/build_desk.py` vloží připravená data do HTML. `scripts/atlas_offline.py` přidá lokální MapLibre a mapové snímky. |
| Prohlížeč | JavaScript a MapLibre vykreslí mapu a obslouží výběr případu, lodi a odhalení reference. |

Při prezentaci spustíš `uv run scripts/serve_atlas.py`. Skript zpřístupní
`app/atlas-offline/` na adrese 127.0.0.1 a otevře ji v prohlížeči. Internet k tomu
není potřeba. Otevřený přímo z disku atlas nenačte vlastní obrázky a mapa zůstane černá. Python s API
komunikuje při přípravě dat. Prohlížeč v demu používá hotový balíček. Nový scan se
promítne do atlasu po novém sestavení. Viz [návod k rebuildu](pipeline.md).

## Jak vznikne jeden případ

1. Ze Sentinel‑1 přes Cerulean převezmeme polohu skvrny a čas snímku.
2. Získáme dostupné AIS polohy z okolí za 12 hodin před snímkem. Rekonstruujeme
   trasy s dostatkem hlášení a porovnáme je s geometrií skvrny.
3. Základní skóre *coverage* měří podíl linie skvrny v toleranci trasy. Druhé
   skóre zohledňuje vzdálenost, stáří a směr průjezdu. Výsledkem je pořadí.
   Skóre 1,21 vyjadřuje geometrickou shodu. Pravděpodobnost původu z něj neznáme.
4. Kde máme modelový výpočet, z bodů trasy odhadneme polohu hypotetického úniku
   v čase snímku. Atlas ukáže zaznamenanou AIS trasu a modrou modelovanou čáru.
   Výchozí slick replay používá povrchový proud s nulovým přímým vlivem větru.
5. U historického případu lze odhalit kandidáta SkyTruth a srovnat pořadí.
   Posunuté kontrolní linie ukazují, jak často stejný postup najde podobnou
   shodu i mimo detekci. Terénní ověření řeší skutečný původ skvrny.

## Co už máme

- Atlas obsahuje 43 scén. U 11 historických scén je dostupný modelovaný překryv.
- V balíčku je 12 čerstvých podnětů ze 118 detekcí v sedmidenním scanu. Atlas
  ukazuje čas scanu. U čerstvých podnětů chybí nezávislá reference.
- Při slabé shodě atlas ukáže **No match**. U kandidáta nad prahem může zobrazit
  nahlášený přístav a odhad příjezdu včetně času načtení registru.
- V historickém hodnocení skončil kandidát SkyTruth první ve 20 z 31
  zařaditelných případů, tedy ve 20 ze všech 72 prověřených. Oba postupy mohou
  používat překrývající se AIS data. Skutečnou přesnost určení zdroje zatím neznáme.
- Metodický desk obsahuje kontroly, přístavní a rybářské analýzy. Experimentální
  ML detektor lodí používá Sentinel‑2 a zatím má smíšené výsledky proti
  jednoduchému pravidlu. Hlavní slick demo používá geometrické skóre.
- Audit jednoho bodu v Oslofjordu našel při kombinaci radaru a optických snímků
  filtrovaných podle oblačnosti 20 kandidátních dnů s mediánem mezery 3 dny.
  Použitelnost konkrétního výřezu potřebuje vlastní kontrolu.

## MVP a další práce

MVP má zvládnout jeden celý analytický průchod offline. Otevřít případ, porovnat
skvrnu s AIS, ukázat model tam, kde existuje, a rozhodnout, co ověřit. Historická
reference se odhalí až po posouzení. Čerstvý scan slouží jako druhá ukázka.

Nejdřív je potřeba vybrat a zafixovat scénu pro pódium a otestovat přesný build na
prezentačním počítači bez sítě. Všechny případy fungovaly ve smoke testu revize
`4c1af23`. Interaktivní test nejnovějšího překryvu zatím není potvrzený.
Potom má smysl párovat modelovanou a pozorovanou trasu stabilním identifikátorem,
porovnat skóre s driftem a bez něj na stejných případech a hledat nezávisle ověřené
zdroje. Současný atlas páruje přes jedinečný interval průjezdu, což je heuristika.
