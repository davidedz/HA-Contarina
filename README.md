# HA-Contarina
[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=davidedz&repository=https%3A%2F%2Fgithub.com%2Fdavidedz%2FHA-Contarina&category=Integrations)

Integrazione per Home Assistant che mostra il calendario della raccolta porta a porta di [Contarina](https://contarina.it).

Richiede Home Assistant 2024.9 o successivo.

## Installazione

1. Installa l'integrazione da HACS e riavvia Home Assistant.
2. Vai in **Impostazioni > Dispositivi e servizi > Aggiungi integrazione** e cerca **Contarina**.
3. Scegli il comune (per Asolo, Castelfranco Veneto, Montebelluna e Treviso anche la zona) e gli orari del promemoria.

Per monitorare più comuni, aggiungi l'integrazione più volte.

Il promemoria è attivo dalle 12:00 del giorno prima alle 08:00 del giorno della raccolta. Gli orari si cambiano quando vuoi con **Configura**, nella pagina dell'integrazione.

## Card

Le card si caricano da sole, non serve aggiungere risorse: le trovi in **Aggiungi scheda**, cercando "Contarina". Se non compaiono subito dopo l'installazione, ricarica la pagina svuotando la cache del browser.

### Raccolta di domani

Mostra i bidoni da esporre. È visibile solo mentre il promemoria è attivo.

```yaml
type: custom:contarina-reminder-card
```

### Raccolta di domani, compatta

La stessa informazione in una sola riga. Nelle dashboard a sezioni la larghezza si regola dalla scheda **Layout**, fino a un minimo di 2 colonne: quando è molto stretta restano le icone e il giorno.

```yaml
type: custom:contarina-compact-card
```

### Prossime raccolte

In alto i giorni che mancano alla raccolta di ciascun rifiuto, sotto il calendario dei prossimi giorni.

```yaml
type: custom:contarina-calendar-card
days: 7
```

### Opzioni

Sono tutte facoltative e modificabili dall'editor grafico.

| Opzione | Card | Descrizione |
| --- | --- | --- |
| `entity` | tutte | Sensore da usare, necessario solo se hai configurato più comuni |
| `title` | raccolta di domani, prossime raccolte | Titolo della card |
| `show_when_inactive` | raccolta di domani | Mostra la card anche quando non c'è nulla da esporre |
| `show_when_inactive` | compatta | Fuori dagli orari del promemoria mostra la prossima raccolta |
| `days` | prossime raccolte | Quanti giorni mostrare, da 1 a 31 (predefinito 7) |
| `tap_action` | tutte | Azione eseguita al tocco (predefinita: nessuna) |
| `hold_action` | tutte | Azione eseguita alla pressione prolungata (predefinita: nessuna) |

Le azioni sono [quelle standard di Home Assistant](https://www.home-assistant.io/dashboards/actions/): aprire i dettagli, cambiare pagina, aprire un link, eseguire un'azione e così via. Ad esempio, per avviare uno script:

```yaml
type: custom:contarina-compact-card
tap_action:
  action: perform-action
  perform_action: script.bidoni_esposti
```

## Sensori

| Sensore | Stato | Attributi principali |
| --- | --- | --- |
| Raccolta da esporre | Rifiuti da esporre, ad esempio `VPL,Umido`; vuoto se il promemoria non è attivo | `active`, `types`, `Date`, `days`, `until` |
| Prossima raccolta | Data della prossima raccolta | `upcoming`, `next_by_type` |

Una raccolta è considerata conclusa all'orario di fine del promemoria.

## Passaggio dalla versione 1

La configurazione YAML è deprecata. All'avvio viene importata automaticamente, mantenendo il sensore esistente, e un avviso in **Impostazioni > Riparazioni** ricorda di rimuovere da `configuration.yaml` la voce `platform: contarina`.

Il sensore ora si attiva alle 12:00 invece che alle 08:00: se usi delle automazioni basate sul vecchio orario, cambialo con **Configura**.
