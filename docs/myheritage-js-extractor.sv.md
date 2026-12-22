# Spara MyHeritages matchningskort som CSV

*In English: [myheritage-js-extractor.md](myheritage-js-extractor.md).*

MyHeritage exporterar inte längre matchningslistan, men sidan
**DNA-matchningar** visar varje matchning som ett kort: namn, ålder,
varifrån, uppskattat släktskap, gemensamt DNA och största segment. Ett
kort skript, som klistras in i webbläsarens DevTools-konsol, läser korten
på de sidor du står på och sparar dem som en CSV-fil. Det läser bara det
sidan redan visar dig; det gör inga egna anrop. Det agerar som du, i
mänsklig takt, och tar sig förbi ingen spärr:
[source-terms.md](source-terms.md) (på engelska).

Skriptet har två delar:

- **Page Notes**, en allmän kärna som håller raderna och skriver CSV:
  [page-notes.js](page-notes.js). Den känner ingen webbplats; dess hem är
  dotfiles-förrådet, och det här är en kopia.
- **MyHeritage-regeln**, som känner korten:
  [myheritage-js-extractor.js](myheritage-js-extractor.js).

Båda ligger bredvid den här sidan, och `sg bookmarklet` gör ett bokmärke
av dem (bookmarklet(1)).

## Så kör du

**Åt någon annan, eller utan konsolen:** `uv run sg bookmarklet --page >
spara-dna-matchningar.html` gör en sida på svenska att skicka. På den
finns ett bokmärke att dra till bokmärkesfältet; ett klick på det i
matchningslistan frågar hur många sidor som ska läsas (högst 10), läser
dem och sparar CSV-filen, allt i dialogrutor.

**Med konsolen**, för längre körningar och enstaka sidor:

1. Öppna **DNA → DNA-matchningar** i Chrome, Edge eller Firefox, välj kit,
   gå till sida 1 och håll fliken framme (en flik i bakgrunden saktar ned
   sina timers).
2. Klicka på bokmärket **Page Notes**: det läser in båda filerna och
   startar en session för det här kitet som `notes`; klickar du igen
   behålls sessionen och dess rader. En session per kit: för nästa kit,
   exportera, gå till dess sida 1 och starta en ny,
   `window.notes = pageNotes.use("myheritage")`. Gör
   bokmärket en gång, från en kopia av det här förrådet: kör
   `uv run sg bookmarklet | pbcopy`, lägg till ett bokmärke och klistra in
   det som dess adress; gör om det när någon av filerna ändras. Öppna
   sedan konsolen för kommandona nedan: `Cmd+Option+J` / `Ctrl+Shift+J` i
   Chrome och Edge, `Cmd+Option+K` / `Ctrl+Shift+K` i Firefox.

   Utan förrådet klistrar du i stället in de två filerna i konsolen,
   kärnan först, och trycker Enter efter var och en (Chrome och Firefox
   vägrar första inklistringen tills du skriver `allow pasting`); starta
   sedan sessionen: `window.notes = pageNotes.use("myheritage")`. I Chrome
   och Edge sparar ett DevTools-snippet (**Sources → Snippets**) filerna
   till nästa gång; kör det med `Cmd+Enter` / `Ctrl+Enter`.
3. `notes.pages(10)` läser den här sidan och de nio följande, klickar på
   Nästa med 3,5–6,5 sekunders paus och väntar in varje sidas kort. En
   rad per sida säger vad den läste. `notes.stop()` avbryter efter sidan
   som pågår; `notes.pages(5, 6)` fortsätter från sida 6. Bara sidan du
   står på: `notes.here(1)`; går du vidare själv, `notes.here(2)` och så
   vidare. Talet namnger sidan, det räknar inte sidor.
4. `notes.exportCsv()` sparar `myheritage_dna_matches_D-<kit>_<datum>.csv`,
   namngiven efter kitet med de sex första tecknen i dess id.

Läser du samma sida igen ersätts dess rader; en matchning som syns två
gånger sparas en gång. Laddar du om sidan försvinner sessionen, så
exportera först. Ta det lugnt: några sidor åt gången, inte hela listan på
en gång.

## Vad den läser

Regeln läser den **svenska** och den **engelska** webbplatsen: den hittar
fälten med deras etiketter (`Gemensamt DNA` eller `Shared DNA`, …) och
vägrar en sida med ingen av dem. En etikett den missar på alla kort nämns i
en varning i konsolen. Värdena sparas som sidan visar dem: decimalkomma eller -punkt,
enheter och matchnings-id:ts prefix `dnamatch-` står kvar. Kolumnerna och exemplen
finns i [den engelska sidan](myheritage-js-extractor.md#what-it-reads).

Filen är UTF-8 med BOM. Skicka den orörd och privat: den namnger dina
matchningar. Projektet läser den som en matchningslista från MyHeritage:
intag känner igen den och föreslår den som kitets `match_list`.
