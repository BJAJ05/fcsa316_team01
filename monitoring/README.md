# Хяналт: Prometheus + Grafana (Лаб 13)

```text
 load.py ──► nginx :8080 ──► backend :8000 ──(GET /metrics, 5 сек тутам)──► Prometheus :9090 ──► Grafana :3001
                              config/metrics.py                              alerts.yml          lms-api.json
```

| Файл | Юу хийдэг |
|---|---|
| `backend/config/metrics.py` | Хүсэлт бүрийг тоолж, хугацааг хэмжинэ. `GET /metrics` нь Prometheus-ийн текст форматаар буцаана |
| `prometheus/prometheus.yml` | `backend:8000/metrics`-ийг 5 секунд тутам уншина (scrape target) |
| `prometheus/alerts.yml` | 4 alert rule: ачаалал > 5 хүсэлт/сек, p95 > 0.5 сек, 5xx алдаа, backend унтарсан |
| `grafana/provisioning/` | Grafana асахад Prometheus data source, dashboard-ыг автоматаар нэмнэ |
| `grafana/dashboards/lms-api.json` | "LMS API хяналт" dashboard: 6 panel |
| `load.py` | Хиймэл ачаалал (зөвхөн Python-ы стандарт сан) |

## Metrics

| Metric | Төрөл | Label | Утга |
|---|---|---|---|
| `lms_http_requests_total` | counter | `method`, `route`, `status` | Хүсэлтийн тоо |
| `lms_http_request_duration_seconds` | histogram | `method`, `route` | Хариу өгөх хугацаа |

`route` нь бодит зам биш, URL загвар (`api/submissions/<int:submission_id>/`), тиймээс label-ийн утга
цөөн байна. Байхгүй хуудас бүгд `unmatched`. `/metrics` өөрийгөө тоолохгүй. `/metrics` нь `/api/` доор
биш тул nginx (`:8080`) түүнийг гадагш дамжуулахгүй, зөвхөн Docker сүлжээн доторх Prometheus уншина.

## Ажиллуулах

```bash
docker compose up -d --build        # backend image-д prometheus-client нэмэгдсэн тул --build заавал
docker compose ps                   # 5 контейнер: db, backend, frontend, prometheus, grafana
```

1. **Prometheus:** <http://localhost:9090> → **Status → Target health**. `lms-backend` нь **UP** байх
   ёстой. **Query** хэсэгт `lms_http_requests_total` гэж бичээд **Execute** дарна.
2. **Grafana:** <http://localhost:3001>, `admin` / `admin` (нууц үг солихыг санал болговол **Skip**).
   Нүүр хуудсанд **LMS API хяналт** dashboard шууд нээгдэнэ (Dashboards → LMS дотор бас бий).
   Data source: **Connections → Data sources → Prometheus** (автоматаар нэмэгдсэн).
3. **Ачаалал үүсгэх** (өөр терминалд, repo-ийн үндсэн хавтсанд):

   ```bash
   python monitoring/load.py                  # 90 сек, ~40 хүсэлт/сек
   ```

   Windows дээр `python` олдохгүй бол `py monitoring/load.py`.
   Dashboard 5 секунд тутам шинэчлэгдэнэ: график өсөхийг харна.
4. **Alert:** ачаалал эхэлснээс ~30–60 секундын дараа <http://localhost:9090/alerts> дээр
   `LmsHighRequestRate` **FIRING** болно. Grafana: **Alerting → Alert rules** (Data source-managed).
   Ачаалал зогссоноос ~1 минутын дараа буцаж **Inactive** болно.

## Dashboard-ын panel-ууд

| Panel | PromQL |
|---|---|
| Хүсэлт / сек (одоо) | `sum(rate(lms_http_requests_total[1m]))` |
| p95 хариу өгөх хугацаа | `histogram_quantile(0.95, sum by (le) (rate(lms_http_request_duration_seconds_bucket[5m])))` |
| Алдаатай хариу (4xx, 5xx) | `100 * sum(rate(lms_http_requests_total{status=~"4..\|5.."}[5m])) / sum(rate(lms_http_requests_total[5m]))` |
| Хүсэлт / сек (route-аар) | `sum by (route) (rate(lms_http_requests_total[1m]))` + босго 5 |
| Хариу өгөх хугацаа p95 (route-аар) | `histogram_quantile(0.95, sum by (le, route) (rate(..._bucket[1m])))` + босго 0.5 сек |
| Хариуны статус код | `sum by (status) (rate(lms_http_requests_total[1m]))` |

## Түгээмэл асуудал

| Асуудал | Шийдэл |
|---|---|
| Target `lms-backend` **DOWN**, `400 Bad Request` | Backend image хуучин эсвэл `ALLOWED_HOSTS`-д `backend` алга. `docker compose up -d --build` |
| Target **DOWN**, `connection refused` | `docker compose logs backend` — backend асаагүй байна |
| `port is already allocated` (9090 эсвэл 3001) | Тухайн портыг ашиглаж буй программыг хаах, эсвэл `docker-compose.yml`-ийн зүүн талын портыг солих |
| Grafana panel "No data" | Цагийн хүрээ (баруун дээд) "Last 15 minutes" эсэх, `load.py` ажиллуулсан эсэх. Prometheus-д target UP эсэх |
| `load.py`: статус `0` | Сайт ажиллахгүй байна: `docker compose ps` |
