<img src="https://raw.githubusercontent.com/superzu/binable-ha/main/custom_components/binable/brand/icon.png" alt="Icona" width="96" align="right">

# binable – Raccolta rifiuti per Home Assistant

Porta in **Home Assistant** il calendario della raccolta differenziata del tuo indirizzo, usando l'API pubblica di
[binable.app](https://binable.app), che riunisce i calendari dei gestori dei rifiuti di molti Paesi.

*English summary below.*

> ⚠️ Progetto indipendente, non affiliato a binable. Le date arrivano dal gestore della tua zona tramite binable:
> in caso di dubbio fa fede il calendario ufficiale del gestore.

## 1. Verifica la copertura

Prima di installare, apri [binable.app](https://binable.app), inserisci **via e numero civico** e controlla che
compaiano le date di raccolta. Se il sito non trova il tuo indirizzo, l'integrazione non potrà fare di meglio.
Annota via, civico, CAP e comune **esattamente come li accetta il sito**.

## 2. (Facoltativo, consigliato) Crea una chiave API

Senza chiave le richieste anonime hanno un limite molto basso. La chiave è gratuita:
[binable.app/en/key/create](https://binable.app/en/key/create).

## 3. Installazione con HACS

1. In Home Assistant apri **HACS → ⋮ → Repository personalizzati**, aggiungi
   `https://github.com/superzu/binable-ha` con tipo **Integrazione**.
2. Cerca **binable**, scaricala e riavvia Home Assistant.
3. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → binable**, inserisci indirizzo e, se ce l'hai,
   la chiave API. L'integrazione fa subito una richiesta di prova e ti avvisa se l'indirizzo non è coperto.

Installazione manuale: copia `custom_components/binable` in `/config/custom_components/` e riavvia.

## Entità create

Un dispositivo per indirizzo (modello = nome del gestore, es. *Consorzio Chierese per i Servizi*) con:

| Entità | Tipo | Stato e attributi |
|---|---|---|
| Carta e cartone, Organico, Indifferenziato, Plastica / multimateriale, Vetro… | sensore data | Prossima raccolta di quel tipo. Attributi: `days_until`, `upcoming` (elenco date), `waste_type`. Vengono creati solo i tipi presenti per il tuo indirizzo, anche se compaiono in seguito (es. alberi di Natale) |
| Carta e cartone – giorni, Organico – giorni… | sensore numerico (d) | Giorni mancanti alla prossima raccolta di quel tipo (0 = oggi, 1 = domani). Attributo `next` con la data. Comodo per grafici, card e condizioni `numeric_state` |
| Prossima raccolta | sensore data | Prima raccolta in calendario. Attributi: `days_until`, `waste_types`, `waste_names` |
| Raccolta oggi / Raccolta domani | sensore testo | Es. `Organico, Vetro` oppure `Nessuna`. Attributi: `waste_types`, `count` |
| Raccolte | calendario | Un evento di un giorno intero per ogni raccolta |

Gli stati si ricalcolano subito dopo mezzanotte, senza nuove chiamate all'API.

## Opzioni

Da **Configura** sull'integrazione puoi cambiare o rimuovere la chiave API e la frequenza di aggiornamento
(1–24 ore, predefinita 6). Se la chiave viene revocata, Home Assistant ti chiede di inserirne una nuova.
Se binable non risponde o il limite di richieste è raggiunto, l'integrazione **mantiene le ultime date valide**.

## Esempio di automazione

Promemoria la sera prima, su notifica e Alexa:

```yaml
automation:
  - alias: "Rifiuti: promemoria serale"
    triggers:
      - trigger: time
        at: "20:30:00"
    conditions:
      - condition: numeric_state
        entity_id: sensor.andezeno_164_chieri_raccolta_domani
        attribute: count
        above: 0
    actions:
      - action: notify.notify
        data:
          title: "Raccolta rifiuti"
          message: "Domani: {{ states('sensor.andezeno_164_chieri_raccolta_domani') }}"
```

(Sostituisci gli ID entità con i tuoi: dipendono dal nome dell'indirizzo.)

## Note sui dati

binable usa categorie nate per la Germania; nei calendari italiani plastica e vetro arrivano di solito come
*multimateriale* (`reusableMaterials`) e *vetro* (`glassContainer`). Se per il tuo gestore la mappatura non torna,
apri una issue indicando gestore e indirizzo di esempio. Le date coprono in genere le settimane successive e vengono
aggiornate periodicamente.

Segnalazioni su indirizzi non coperti o date sbagliate vanno fatte a binable:
[github.com/binable/feedback](https://github.com/binable/feedback/issues).

---

## English summary

Waste collection calendar for Home Assistant, powered by the public [binable.app](https://binable.app) API.
First check on binable.app that your address is covered, optionally create a free API key
([binable.app/en/key/create](https://binable.app/en/key/create)), then add this repository to HACS as a custom
repository (category: Integration) and configure it from the UI with your address. You get one date sensor and one days-until sensor per
waste type, a *next collection* sensor, *today* / *tomorrow* text sensors and a calendar entity. Updates every 6 hours
by default; the last valid data is kept if the API is unreachable or rate-limited. Not affiliated with binable.
