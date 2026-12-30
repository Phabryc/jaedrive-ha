# JaeDrive per Home Assistant

[English](guide.md)

## Requisiti

- Home Assistant **2026.11 o successivo** e un account amministratore per installare l’integrazione.
- Un account JaeDrive abilitato all’integrazione, associato all’app JaeDrive in auto, e un **abbonamento cloud attivo** per ricevere i dati del veicolo.
- Connessione Internet per Home Assistant e sincronizzazione cloud dall’auto. Home Assistant apre la connessione verso JaeDrive Cloud, quindi puoi lasciare chiuse le porte in ingresso del router.

## Installare e collegare l’account

1. In Home Assistant apri **Impostazioni → Marketplace** e cerca **JaeDrive**. Se manca dal catalogo, usa **Aggiungi da link** e incolla `https://github.com/Phabryc/jaedrive-ha`. Collega GitHub se richiesto. [Guida ufficiale al Marketplace](https://www.home-assistant.io/integrations/marketplace/).
2. Installa **JaeDrive** e riavvia Home Assistant.
3. Apri **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**, quindi scegli **JaeDrive**.
4. Lascia aperta la procedura in Home Assistant e segui il link mostrato. Accedi con lo stesso account JaeDrive che usi in auto. Se il sito chiede un codice, inserisci quello mostrato in Home Assistant.
5. Controlla i permessi, premi **Autorizza** e torna in Home Assistant. La procedura si conclude automaticamente.
6. Apri l’integrazione in **Dispositivi e servizi → JaeDrive**. Vedrai un dispositivo per ogni auto sincronizzata e un dispositivo JaeDrive per lo stato dell’abbonamento. Sul sito, in [Impostazioni → Integrazioni](https://jaedrive.com/settings/integrations), trovi l’istanza collegata e i permessi concessi.

## Scegliere i permessi

| Permesso | Cosa abilita |
|---|---|
| Auto, chilometri, batteria, viaggi e statistiche | Obbligatorio. Fornisce i dati del veicolo in sola lettura. |
| Posizione dell’ultimo parcheggio | Facoltativo. Aggiunge il rilevatore di posizione e la mappa del parcheggio. |
| Posizione dell’auto in diretta e tratto recente del percorso | Facoltativo. Alimenta la card Live Tracking quando il tracciamento è attivo anche nell’app. |
| Casa in auto | Facoltativo. Rende disponibili nel Deck e nelle automazioni JaeDrive le entità che scegli in Home Assistant. |
| Messaggi in auto | Facoltativo, spento di serie. Permette a Home Assistant di mostrare messaggi di testo sullo schermo dell’auto. |

Per cambiare i permessi apri **Impostazioni → Dispositivi e servizi → JaeDrive → ⋮ → Riconfigura** in Home Assistant e completa nuovamente l’autorizzazione sul sito.

## Creare la dashboard JaeDrive

1. In Home Assistant apri **Impostazioni → Dashboard → Aggiungi dashboard**.
2. Scegli **JaeDrive** tra le dashboard personalizzate. Salva e aprila. Durante la creazione puoi aggiungerla alla barra laterale.
3. La dashboard crea una vista per ogni auto e seleziona le card in base ai dati e ai permessi disponibili. Per esempio, una vista senza permessi di posizione omette le funzioni che li richiedono.

Per modificare il layout, apri la dashboard, premi la matita, poi **⋮ → Prendi il controllo**. I valori delle entità continuano ad aggiornarsi, mentre il layout diventa manuale. Puoi creare una seconda dashboard JaeDrive per riavere il layout automatico. [Gestire le dashboard in Home Assistant](https://www.home-assistant.io/dashboards/dashboards/).

![Dashboard JaeDrive in Home Assistant con stato dell’auto, parcheggio, viaggi e statistiche](images/dashboard.jpg)

*Dashboard generata automaticamente in un’istanza di prova con dati dimostrativi.*

### Dashboard con sole card native

Crea una dashboard vuota, aprila e vai su **Modifica dashboard → ⋮ → Editor di configurazione grezza**. Incolla il contenuto di [`dashboards/jaedrive.yaml`](../dashboards/jaedrive.yaml). Sostituisci gli ID con quelli della tua auto e rimuovi le entità assenti. Per un’auto elettrica, ad esempio, togli i riferimenti al carburante anche dai grafici. Se hai scelto di non condividere il parcheggio, rimuovi la sezione **Parking**.

## Aggiungere le singole card

Apri una dashboard modificabile, premi la matita, scegli **Aggiungi scheda** e cerca **JaeDrive**. Le card vengono caricate dall’integrazione. Nell’editor grafico puoi scegliere il **Veicolo** e impostare il **Titolo della scheda**. L’anteprima si aggiorna mentre modifichi i campi. Se li lasci vuoti, la scheda usa il primo veicolo disponibile e il titolo predefinito.

![Editor della card Ultimo viaggio con i campi Veicolo e Titolo e l’anteprima](images/card-editor.jpg)

*Editor della card Ultimo viaggio con un veicolo dimostrativo selezionato.*

| Tipo YAML | Cosa mostra |
|---|---|
| `custom:jaedrive-car-card` | Batteria, carburante, autonomie, chilometri, tagliando, ultimo aggiornamento e stato dell’abbonamento. |
| `custom:jaedrive-last-trip-card` | Ultimo viaggio con partenza e destinazione, durata, distanza, velocità media e consumi disponibili. Sulle plug-in include anche i dati di energia e rigenerazione quando presenti. |
| `custom:jaedrive-trips-card` | Contatori manuali Trip A e Trip B, con i nomi impostati nell’app. |
| `custom:jaedrive-stats-card` | Distanza, numero di viaggi, consumi e quota elettrica disponibili negli ultimi 30 giorni. |
| `custom:jaedrive-parking-card` | Ultimo indirizzo, orario del parcheggio e mappa, con il permesso di parcheggio. |
| `custom:jaedrive-live-card` | Ultima posizione ricevuta, ora del rilevamento e tratto recente del percorso, con il permesso live. |

Per aggiungere una singola card da YAML, seleziona **Manuale** nel selettore delle card e incolla, ad esempio:

```yaml
type: custom:jaedrive-last-trip-card
title: Ultimo tragitto casa-lavoro
```

Per più auto scegli il dispositivo nell’editor visivo. Se lavori in YAML, copia il valore `device_id` che l’editor genera per quel dispositivo.

Il campo facoltativo per il titolo è disponibile da JaeDrive 0.7.3. [Licenza e avvisi](../README.md#license-and-notices).

## Usare i dati e le automazioni

- **Entità.** Apri il dispositivo della tua auto in **Impostazioni → Dispositivi e servizi → JaeDrive** per vedere gli ID effettivi. Gli esempi usano gli ID predefiniti. Home Assistant può aggiungere un suffisso come `_2` per una seconda auto.
- **Cronologia e viaggi.** Apri un’entità per vederne la cronologia. I dati e i costi dipendono da cosa l’auto ha sincronizzato. I costi richiedono anche i prezzi di carburante o elettricità pertinenti. Le unità seguono le preferenze del profilo JaeDrive.
- **Live Tracking.** Attivalo nell’app JaeDrive e autorizzalo anche in Home Assistant. Quando l’auto è offline, controlla l’ora del dato: puoi continuare a vedere l’ultima posizione, oppure il parcheggio se più recente e condiviso.

Per una prova, crea un’automazione in **Impostazioni → Automazioni e scene** e incolla questa configurazione nell’editor YAML dell’automazione. Sostituisci `event.jaedrive_trip` con l’ID dell’entità evento della tua auto. Al prossimo viaggio registrato riceverai una notifica persistente in Home Assistant.

```yaml
alias: JaeDrive - Viaggio concluso
triggers:
  - trigger: event.received
    target:
      entity_id: event.jaedrive_trip
    options:
      event_type:
        - trip_ended
actions:
  - action: persistent_notification.create
    data:
      title: JaeDrive
      message: "JaeDrive ha registrato la fine di un viaggio."
mode: single
```

### Casa in auto

1. Concedi il permesso **Casa in auto** durante l’autorizzazione. Puoi aggiungerlo anche da **Riconfigura**.
2. In Home Assistant apri **Dispositivi e servizi → JaeDrive → Configura** e seleziona fino a 50 entità.
3. Nell’app JaeDrive apri la categoria **Casa** durante la configurazione di un tasto Deck oppure scegli un’azione Casa nell’editor delle automazioni.

Una luce o un interruttore può essere acceso e spento. Pulsanti, scene e script possono essere eseguiti. Tapparelle, garage e cancelli possono essere aperti, chiusi e fermati. Sensori, serrature e allarmi mostrano lo stato. Se Home Assistant è irraggiungibile, i comandi scadono subito.

### Messaggi in auto

1. Concedi il permesso **Messaggi in auto** da **Riconfigura** (è spento di serie). Compare un’entità **Messaggio** per ogni auto.
2. Nell’app JaeDrive (1.5.0 B8 o successiva) accendi **Impostazioni → Avvisi → Messaggi da Home Assistant**. **Solo da fermo** tiene il messaggio finché l’auto non si ferma.
3. Manda un testo da un’automazione:

```yaml
action: notify.send_message
target:
  entity_id: notify.jaedrive_message
data:
  title: Casa
  message: "La lavatrice ha finito"
```

Solo testo, fino a 160 caratteri, al massimo 5 messaggi al minuto per auto. Se l’auto è spenta o senza rete il messaggio viene scartato dopo circa 2 minuti.

## Risolvere i problemi

| Sintomo | Cosa controllare |
|---|---|
| Il link è scaduto o l’account è diverso | Riavvia l’aggiunta o la riconfigurazione da Home Assistant. Accedi con l’account JaeDrive già associato all’auto. |
| Sul sito l’integrazione risulta non disponibile | Verifica che la funzione Home Assistant sia abilitata per il tuo account JaeDrive. |
| L’integrazione è collegata ma i sensori non hanno dati | Controlla l’abbonamento cloud e verifica in JaeDrive che l’auto abbia completato almeno una sincronizzazione. |
| Non compaiono le card oppure appare “Custom element doesn't exist” | Verifica che JaeDrive sia installato, riavvia Home Assistant e ricarica la pagina nel browser. |
| La posizione non compare | Controlla il permesso specifico di parcheggio o live. Per il live, verifica anche l’impostazione nell’app e aspetta il primo dato. |
| Il collegamento è stato revocato | Apri la richiesta di riautorizzazione in Home Assistant e autorizza di nuovo l’account. Per revocare tu l’accesso, seleziona **Scollega** accanto all’istanza in [Impostazioni → Integrazioni](https://jaedrive.com/settings/integrations). |

Per una segnalazione su [GitHub Issues](https://github.com/Phabryc/jaedrive-ha/issues), indica le versioni di Home Assistant e di JaeDrive, i passaggi per riprodurre il problema e gli errori pertinenti da **Impostazioni → Sistema → Registri**. Rimuovi codici, indirizzi e coordinate prima di condividere i registri.
