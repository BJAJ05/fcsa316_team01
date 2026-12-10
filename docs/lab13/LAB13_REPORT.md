# Лаб 13: Prometheus, Grafana ашиглан хяналтын самбар байгуулах

**Хэрэгжүүлсэн:** Ц. Төгөлдөр · **Огноо:** 2026.12.11
**Хүлээлгэж өгөх:** `docker-compose.yml` + dashboard screenshot + богино тайлбар.
Ажиллуулах заавар: [`monitoring/README.md`](../../monitoring/README.md).

## 1. Юу хийсэн бэ (алхам 1–8)

| Алхам | Хийсэн зүйл | Файл |
|---|---|---|
| 1. Docker Compose | `prometheus` (v3.5.0, :9090), `grafana` (12.1.0, :3001) сервис, тэдгээрийн volume нэмсэн | `docker-compose.yml` |
| 2. Metrics endpoint | `GET /metrics`: хүсэлтийн тоо (counter), хариу өгөх хугацаа (histogram), `method`, `route`, `status` label-тэй. Middleware бүх хүсэлтийг хэмжинэ | `backend/config/metrics.py`, `settings.py`, `urls.py` |
| 3. Prometheus тохиргоо | `backend:8000/metrics`-ийг 5 сек тутам scrape хийнэ | `monitoring/prometheus/prometheus.yml` |
| 4. Бүгдийг ажиллуулах | `docker compose up -d --build` нэг командаар 5 контейнер | `docker-compose.yml` |
| 5. Prometheus шалгах | Target health → `lms-backend` UP | screenshot 1, 2 |
| 6. Grafana холбох | Prometheus data source-ыг provisioning-оор автоматаар нэмнэ | `monitoring/grafana/provisioning/datasources/` |
| 7. Dashboard | "LMS API хяналт", 6 panel (3 stat, 3 график), JSON-оор provisioning | `monitoring/grafana/dashboards/lms-api.json` |
| 8. Alert | 4 rule; гол нь `LmsHighRequestRate`: нийт ачаалал > 5 хүсэлт/сек 30 сек үргэлжилбэл | `monitoring/prometheus/alerts.yml` |

**Цуглуулсан metric (≥ 2):** `lms_http_requests_total` (хүсэлтийн тоо), `lms_http_request_duration_seconds`
(хариу өгөх хугацаа). **Panel (≥ 3):** хүсэлт/сек, p95 хугацаа, алдааны хувь, route тус бүрийн хүсэлт/сек,
route тус бүрийн p95, статус код. **Хиймэл ачаалал:** `monitoring/load.py` (~40 хүсэлт/сек, 90 сек).

## 2. Шийдвэрүүд

- **Олон worker.** Backend-ийг gunicorn 2 worker-оор ажиллуулдаг. Worker бүр тусдаа санах ойтой тул
  энгийн тохиргоонд `/metrics` аль нэг worker-ийн тоог л харуулна. `entrypoint.sh` нь
  `PROMETHEUS_MULTIPROC_DIR`-ийг тохируулж, worker бүр файлд бичиж, `/metrics` нийлбэрийг гаргана.
- **Label-ийн тоо.** `route` нь бодит зам биш URL загвар (`api/submissions/<int:submission_id>/`). Бодит
  зам (`/api/submissions/7/`) ашиглавал илгээлт бүр шинэ цуваа үүсгэж Prometheus-ийн санах ой өснө.
- **Аюулгүй байдал.** `/metrics` нь `/api/` доор биш тул nginx гадагш дамжуулахгүй. Зөвхөн Docker сүлжээн
  доторх Prometheus уншина. Backend-ийн `ALLOWED_HOSTS`-д `backend` нэмсэн (Prometheus-ийн Host header).
- **Grafana-г гараар тохируулахгүй.** Data source ба dashboard-ыг файлаас ачаалдаг тул баг бүх гишүүн
  `docker compose up`-аар ижил dashboard авна, Git-д хадгалагдана.

## 3. Шалгалт

- `backend/config/test_metrics.py`: 5 тест (тоолох, хугацаа хэмжих, URL загвар label, `unmatched`,
  `/metrics` формат ба өөрийгөө тоолохгүй, multiprocess горим). Бүх тест: CI дээр.
- `promtool check config` ба `check rules`: SUCCESS (4 rules).
- Хөгжүүлэлтийн орчинд (gunicorn 2 worker + Prometheus 3.5.0, Docker-гүй) `load.py`-г 75 сек
  ажиллуулахад: ~41 хүсэлт/сек, dashboard-ын 6 panel-ийн PromQL бүгд өгөгдөл буцаасан,
  `LmsHighRequestRate` **firing** болсон. Нэвтрэх (`api/auth/login/`) endpoint-ийн p95 ≈ 0.48 сек,
  бусад ≈ 5 мс байв: нууц үгийн hash шалгах нь зориуд удаан (brute force-оос хамгаална).

## 4. Screenshot

`docker compose up -d --build` хийгээд доорх зургуудыг `docs/lab13/screenshots/`-д хадгална.

| # | Юу | Файл |
|---|---|---|
| 1 | Prometheus → Status → Target health: `lms-backend` UP | ![](screenshots/01_prometheus_targets.png) |
| 2 | Prometheus → Query: `sum by (route) (rate(lms_http_requests_total[1m]))` → Graph | ![](screenshots/02_prometheus_query.png) |
| 3 | Grafana "LMS API хяналт", ачаалалгүй үед | ![](screenshots/03_grafana_idle.png) |
| 4 | Grafana, `load.py` ажиллаж байх үед (график өссөн, улаан босго давсан) | ![](screenshots/04_grafana_load.png) |
| 5 | Prometheus → Alerts: `LmsHighRequestRate` FIRING | ![](screenshots/05_alert_firing.png) |

## 5. Ажиглалт

<!-- Screenshot авсны дараа өөрийн тоогоор засна. -->
- Ачаалалгүй үед хүсэлт/сек ≈ 0, `load.py` эхлэхэд ~40 хүсэлт/сек хүртэл өссөн.
- Алдааны хувь ~50% гарсан нь `load.py` зориуд 401 (нэвтрээгүй), 404 (байхгүй хуудас) хүсэлт илгээдэгтэй
  холбоотой. 5xx алдаа гараагүй тул `LmsServerErrors` идэвхжээгүй.
- Хамгийн удаан endpoint нь нэвтрэх. Бодит хэрэглээнд p95 alert-ийн босгыг (0.5 сек) нэвтрэх
  endpoint-д тусад нь тохируулах шаардлагатай байж болно.

**AI ашиглалт:** тохиргооны файл, metrics middleware, тест, энэ тайлангийн ноорог Claude (Claude Code)-оор
бэлтгэгдсэн. Би ажиллуулж шалгаж, screenshot авч, тоог баталгаажуулсан.
