# Počasí v Říčanech – tento den v minulých letech

Statická jednostránková aplikace (`index.html`, data jsou vložená uvnitř, žádný backend).

- Teplota: ČHMÚ Průhonice (díry doplněny z Prahy-Kbel), sníh a srážky: ČHMÚ Říčany.
- `python build.py` stáhne data z opendata.chmi.cz a přegeneruje `index.html` ze `template.html`.
- GitHub Action to dělá každý týden; Cloudflare Pages publikuje kořen repozitáře (bez build příkazu).

Zdroj dat: ČHMÚ, https://opendata.chmi.cz/
