# SonarQube ашиглах заавар

SonarQube нь кодыг шалгаж алдаа (bug), эмзэг байдал (vulnerability), муу кодын шинж (code smell),
аюулгүй байдлын эргэлзээтэй хэсэг (security hotspot), давхардал, тестийн хамрах хүрээг (coverage)
нэг самбар дээр харуулдаг.

Repo-д байгаа тохиргоо:

| Файл | Үүрэг |
|---|---|
| [`sonar-project.properties`](../../sonar-project.properties) | Юуг, хэрхэн шалгах (код, тест, тайлангууд) |
| [`scripts/sonar-scan.sh`](../../scripts/sonar-scan.sh) | Coverage, Pylint, ESLint тайлан бэлдээд scanner ажиллуулна |

Сервер болон token нь хүн бүрийн компьютер дээр байна, **git-д хэзээ ч орохгүй**.

## 1. Шаардлага

| Юу | Хэрэгцээ | Шалгах |
|---|---|---|
| Java 21 | SonarQube сервер | `java -version` |
| Node.js 22.12 эсвэл шинэ | Scanner (`npx @sonar/scan`) | `node -v` |
| Backend орчин | Тест, Pylint тайлан | `backend/venv`, `pip install -r requirements-dev.txt` |
| Frontend орчин | ESLint тайлан | `frontend/`-д `npm ci` |
| ~2 GB санах ой | Сервер ажиллах үед | Minikube зэрэг том зүйлсийг түр зогсооно |
| ~1 GB диск | Сервер | Мөн дискний 10%-иас дээш сул байх ёстой (7-р хэсгийг үзнэ үү) |

`scripts/sonar-scan.sh` нь Linux/macOS-д зориулсан. Windows дээр WSL ашиглах эсвэл script доторх
алхмуудыг гараар ажиллуулна.

## 2. Серверийг суулгах (нэг удаа)

1. <https://www.sonarsource.com/products/sonarqube/downloads/> хуудаснаас **Community Build**-ийн
   ZIP-ийг татна.
2. Repo-гоос **гадна** задална:
   ```bash
   unzip sonarqube-<хувилбар>.zip -d ~      # → ~/sonarqube-<хувилбар>
   ```
3. ZIP-ийг устгаж болно, задалсан хавтас нь бүтэн сервер.

## 3. Анхны тохиргоо (нэг удаа)

1. Серверийг эхлүүлнэ (4-р хэсэг), <http://localhost:9000> нээнэ.
2. `admin` / `admin`-аар нэвтэрч, шинэ нууц үг тавина.
3. **Create a local project**:
   - Display name: `fcsa316 LMS`
   - Project key: **`fcsa316-lms`** (`sonar-project.properties`-ийн `sonar.projectKey`-тэй яг таарна)
   - Main branch: `main` → **Next** → **Use the global setting** → **Create project**
4. **Locally** сонгож token үүсгэнэ (хугацааг нь сонгоно), хуулна.
5. Token-оо repo-гоос гадна, зөвхөн өөртөө уншигдах файлд хадгална (бичихэд дэлгэцэнд харагдахгүй):
   ```bash
   ( umask 077; read -rsp 'Token: ' t && printf '%s' "$t" > ~/.sonar-token ); echo
   ```
   Token-ийг git, чат, screenshot-д **бүү** оруул.

## 4. Өдөр тутмын ажил

**Эхлүүлэх** (~1 минут):
```bash
~/sonarqube-<хувилбар>/bin/linux-x86-64/sonar.sh start
curl -s localhost:9000/api/system/status      # "status":"UP" гарах хүртэл давтана
```
macOS: `bin/macosx-universal-64/sonar.sh start`. Windows: `bin\windows-x86-64\StartSonar.bat`.

**Шалгах** (repo-ийн дурын хавтаснаас):
```bash
SONAR_TOKEN=$(cat ~/.sonar-token) scripts/sonar-scan.sh                     # ~3 мин, тестийг ажиллуулна
SONAR_SKIP_TESTS=1 SONAR_TOKEN=$(cat ~/.sonar-token) scripts/sonar-scan.sh  # ~40 сек, өмнөх coverage-ийг ашиглана
```

Script дараах алхмуудыг хийнэ. Үүсэх тайлангууд `.gitignore`-д орсон.

| Алхам | Команд | Үр дүн |
|---|---|---|
| 1 | `pytest --cov --cov-report=xml` (`backend/`) | `backend/coverage.xml` |
| 2 | `pylint . --exit-zero` (parseable хэлбэр) | `backend/pylint-report.txt` |
| 3 | `npx eslint . --format json` (`frontend/`) | `frontend/eslint-report.json` |
| 4 | `npx @sonar/scan` | Сервер рүү илгээнэ; `ANALYSIS SUCCESSFUL` гарна |

Өөр сервер ашиглах бол `SONAR_HOST_URL=http://...` гэж өгнө (анхдагч нь `http://localhost:9000`).

**Үзэх**: <http://localhost:9000/dashboard?id=fcsa316-lms> (сервер тайланг хэдэн секундэд боловсруулна).

| Таб | Юу харуулах вэ |
|---|---|
| Overview | Quality Gate, Reliability/Security/Maintainability үнэлгээ (A–E), coverage, давхардал |
| Issues | Илэрсэн асуудал бүр; нээхэд "Why is this an issue?" тайлбар гарна |
| Security Hotspots | Хүн нягталж "Safe" эсвэл "Fixed" гэж шийдэх ёстой хэсгүүд |
| Code | Файл бүрийн мөрүүд: тестэд хамрагдсан (ногоон), хамрагдаагүй (улаан) |
| Measures | Бүх хэмжүүр, файл бүрээр |

Pylint, ESLint-ийн олдворууд Issues дотор "external" асуудал болж харагдана. Frontend-д тест байхгүй
тул нийт coverage backend-ийнхээс бага харагдана.

**Зогсоох**:
```bash
~/sonarqube-<хувилбар>/bin/linux-x86-64/sonar.sh stop
```
Үр дүн серверийн өгөгдлийн санд хадгалагдана, дараа нь дахин эхлүүлэхэд шууд харагдана.

## 5. Үр дүнг шийдвэрлэх (triage)

Олдвор бүрийг нэг бүрчлэн уншаад дараах гурвын аль нэгээр шийднэ.

| Тохиолдол | Юу хийх | Жишээ |
|---|---|---|
| Жинхэнэ асуудал | Кодыг засаад дахин scan хийнэ | Promise-ийн алдааг барихгүй орхисон |
| Зориуд ингэж хийсэн | Issues дээр **Accept**, шалтгааныг comment-д бичнэ | Гүйлгэдэг хүснэгтийн `tabIndex` (гараар гүйлгэхэд хэрэгтэй) |
| Буруу илрүүлэлт | **False positive**, шалтгааныг comment-д бичнэ | Django-гийн `"password_too_short"` алдааны кодыг нууц үг гэж үзсэн |

- Security Hotspot бүрийг **Review** хийж "Safe" эсвэл "Fixed" гэж тэмдэглэнэ.
- Шалтгаангүйгээр Accept/False positive хийхгүй (`# pylint: disable`-тай адил дүрэм).
- Accept/False positive тэмдэглэхэд нэвтэрсэн хэрэглэгч (admin) хэрэгтэй. Scan хийх token үүнийг
  хийх эрхгүй.
- **Quality Gate** ("Sonar way") нь зөвхөн **шинэ код**-ыг шалгадаг. Тиймээс анхны scan үргэлж
  "Passed" гарна, дараагийн scan-ууд өөрчлөгдсөн кодыг шалгана.

## 6. Тохиргоо (`sonar-project.properties`)

| Түлхүүр | Утга |
|---|---|
| `sonar.sources` | `backend`, `frontend/src` |
| `sonar.tests`, `sonar.test.inclusions` | `backend` доторх `test_*.py`, `tests.py`, `conftest.py` |
| `sonar.exclusions` | Тестийн файлууд (source-д давхар тоологдохгүй), migration, venv, node_modules, dist |
| `sonar.python.version` | `3.12` |
| `sonar.python.coverage.reportPaths` | `backend/coverage.xml` |
| `sonar.python.pylint.reportPaths` | `backend/pylint-report.txt` |
| `sonar.coverage.exclusions` | pytest-cov-ийн орхидог файлууд (`manage.py`, `asgi.py`, `wsgi.py`, `settings_test.py`) |
| `sonar.eslint.reportPaths` | `frontend/eslint-report.json` |

Шинэ app эсвэл хавтас нэмэхэд ихэвчлэн юу ч өөрчлөх шаардлагагүй, учир нь `backend`, `frontend/src`
бүхэлдээ шалгагдана.

## 7. Түгээмэл асуудал

| Шинж тэмдэг | Шалтгаан, шийдэл |
|---|---|
| `sonar.sh status` → "not running" | `~/sonarqube-<хувилбар>/logs/` доторх `sonar.log`, `es.log`, `web.log`-ийг уншина |
| "Not enough free disk space ... at least X is required" | SonarQube дискний 10%-иас дээш сул зай шаарддаг. Зай гаргана. Эсвэл **зөвхөн локал туршилтад** `conf/sonar.properties`-ийн төгсгөлд `sonar.search.javaAdditionalOpts=-Dcluster.routing.allocation.disk.threshold_enabled=false` нэмээд дахин эхлүүлнэ |
| Elasticsearch-ийн `vm.max_map_count` алдаа (Linux) | `sysctl vm.max_map_count` 524288-аас бага бол `sudo sysctl -w vm.max_map_count=524288` |
| Port 9000 эзэлсэн | `ss -ltnp \| grep 9000`. SonarQube аль хэдийн ажиллаж байж магадгүй |
| Scan 401 / "Not authorized" | Token-ий хугацаа дууссан. My Account → Security → шинэ token → 3-р хэсгийн 5-р алхмаар дахин хадгална |
| Scan удаан, компьютер гацах | Санах ой хүрэлцэхгүй. Minikube зэргийг зогсооно |
| ESLint-ийн импорт "No input file found for ... vite.config.js" | Хэвийн: `frontend/src`-ээс гадуурх файл тул шалгагдахгүй |
