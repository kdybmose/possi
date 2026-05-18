# possi – investeringsrobot

Ja — her er en fungerende start på en robot, der:

1. **Crawler internettet hver nat** via finansnyheds-feeds.
2. **Finder mulige investeringscases** via keyword-baseret scoring.
3. **Verificerer muligheder** med mindst 2 uafhængige checks (likviditet, trend, momentum).
4. **Gemmer en morgenrapport**, som du kan få præsenteret kl. 09:00.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Kør robotten manuelt

```bash
python3 investment_robot.py
```

Rapporten gemmes i `reports/`.

## Planlægning: kør hver nat + rapport kl. 09:00

Eksempel med `cron`:

```cron
# Kør crawling/verificering hver nat kl. 02:30
30 2 * * * cd /workspace/possi && /usr/bin/python3 investment_robot.py >> /workspace/possi/data/cron.log 2>&1

# (Valgfrit) push seneste rapport til dig kl. 09:00 via dit eget notifications-script
0 9 * * * cd /workspace/possi && /usr/bin/python3 scripts/send_latest_report.py
```

> Hvis du vil, kan jeg næste skridt bygge automatisk levering via e-mail, Telegram eller Slack præcis kl. 09:00.

## Konfiguration

Filen `robot_config.json` oprettes automatisk ved første kørsel. Du kan ændre:

- `watchlist`
- `min_score`
- `min_avg_volume`
- `timezone`
- `report_time`

## Vigtigt

Dette værktøj er et **screening-system** og ikke finansiel rådgivning.


## Hvordan bliver den præsenteret for dig?

Lige nu sker præsentationen på 2 niveauer:

1. `investment_robot.py` laver rapporten om natten i `reports/`.
2. `scripts/send_latest_report.py` præsenterer den kl. 09:00 ved at:
   - printe rapporten i terminal/logs (altid),
   - og valgfrit sende den til Slack, hvis `SLACK_WEBHOOK_URL` er sat.

Eksempel på cron kl. 09:00:

```cron
0 9 * * * cd /workspace/possi && /usr/bin/python3 scripts/send_latest_report.py >> /workspace/possi/data/delivery.log 2>&1
```

Hvis du vil, kan jeg udvide til e-mail eller Telegram i næste version.


## E-mail levering (dybmose@hotmail.com)

Ja — den kan sende til `dybmose@hotmail.com`.

`scripts/send_latest_report.py` bruger e-mail som en valgfri kanal. Modtager er som standard sat til `dybmose@hotmail.com`, men kan overskrives med `EMAIL_TO`.

Sæt disse miljøvariabler (eksempel):

```bash
export SMTP_HOST="smtp.office365.com"
export SMTP_PORT="587"
export SMTP_USER="din_afsender@outlook.com"
export SMTP_PASSWORD="din_app_password_eller_smtp_password"
export EMAIL_FROM="din_afsender@outlook.com"
# Valgfri - standard er dybmose@hotmail.com
export EMAIL_TO="dybmose@hotmail.com"
```

Kør levering manuelt:

```bash
python3 scripts/send_latest_report.py
```

Cron kl. 09:00 med e-mail:

```cron
0 9 * * * cd /workspace/possi && SMTP_HOST="smtp.office365.com" SMTP_PORT="587" SMTP_USER="din_afsender@outlook.com" SMTP_PASSWORD="..." EMAIL_FROM="din_afsender@outlook.com" /usr/bin/python3 scripts/send_latest_report.py >> /workspace/possi/data/delivery.log 2>&1
```
