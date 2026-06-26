# onvif-ptz-dashboard

Dashboard self-hosted per rete locale per visualizzare e controllare telecamere ONVIF PTZ con live video tramite go2rtc/WebRTC.

## Avvio

```bash
cp .env.example .env
docker compose up -d --build
```

Apri la UI su:

```text
http://localhost:3000
```

Credenziali iniziali: `admin` / `password`, configurabili in `.env`.

## Porte

- `3000`: web UI React servita da Nginx
- `8000`: API FastAPI
- `1984`: API e UI go2rtc
- `8554`: RTSP go2rtc
- `8555/tcp` e `8555/udp`: WebRTC go2rtc

## Telecamere di esempio

Al primo avvio, se il database SQLite e vuoto, vengono create:

- Camera 20: `192.168.1.20:8000`, utente `admin`
- Camera 15: `192.168.1.15:8000`, utente `admin`

Disattiva il seed impostando `SEED_EXAMPLE_CAMERAS=false` in `.env`.

## Aggiungere una telecamera

1. Entra nella UI.
2. Apri `Telecamere`.
3. Compila nome, host, porta ONVIF, utente, password e nome stream.
4. Salva.
5. Premi `Rigenera go2rtc` per riscrivere `/config/go2rtc.yaml` e provare il reload di go2rtc.

Il backend non restituisce mai le password delle telecamere nelle risposte API.

## Uso WASD e PTZ

- Clicca una camera per selezionarla.
- `W`: su
- `A`: sinistra
- `S`: giu
- `D`: destra
- combinazioni WASD: diagonali
- `Q`: zoom out
- `E`: zoom in
- rilascio tasto: stop

I pulsanti PTZ nella card inviano `ContinuousMove` quando premuti e `Stop` quando rilasciati.

## Verifica ONVIF

Dalla pagina `Telecamere`, usa `Test ONVIF` sulla camera. Il backend prova a creare i servizi ONVIF e a leggere i profili media disponibili.

Per verificare da shell:

```bash
curl -u admin:password http://localhost:8000/api/cameras
```

## Log

```bash
docker compose logs -f backend
docker compose logs -f go2rtc
docker compose logs -f frontend
```

Gli errori ONVIF/PTZ/stream vengono loggati senza password in chiaro.

## Limiti noti

- Audio bidirezionale non incluso nella prima versione; dipende dalla camera e dalla configurazione go2rtc.
- Alcune camere ONVIF richiedono profili, permessi o firmware particolari per PTZ.
- Il reload di go2rtc viene tentato via API; se l'immagine go2rtc in uso non supporta l'endpoint, riavvia il servizio con `docker compose restart go2rtc`.
