# FastAPI web server benchmark

Сравнение 14 конфигураций ASGI-серверов (uvicorn, granian, gunicorn) под нагрузкой k6 на минимальном приложении FastAPI из трёх эндпоинтов. Один стенд (4 vCPU), 2 воркера на сервер, открытая модель нагрузки (constant-arrival-rate).

## TL;DR

- **`/ok` @ 10k rps:** все 14 конфигураций выходят на 9.6–9.9k rps (цель почти достигнута), разброс 1–3% лежит на уровне шума. Реальный сигнал здесь — цена по CPU: httptools/zuvloop-конфигурации тратят ~82–105% CPU (из 200%), h11-конфигурации — ~143–153%, а p50 у h11 в 2–3 раза выше (0.5–0.7 мс против 0.2 мс).
- **HTTP-парсер важнее event loop'а.** Чисто питоновский h11 стабильно хуже всех у uvicorn и `gunicorn-uvicorn-h11-worker` (больше CPU, ниже rps на sleep-эндпоинтах: например `/sleep/1000` 6.3–6.8k против 7.4–7.9k у httptools). Замена loop'а (asyncio / uvloop / zuvloop / rloop) даёт скромные и непоследовательные отличия.
- **`/sleep/*` @ 10k rps** упираются в планирование тысяч одновременных таймеров/соединений в event loop и в лимит VU у k6 (rps 6.3–9.0k из 10k). Лидирует granian (`/sleep/1000`: 8.0–8.4k против ≤7.9k у остальных), но это ещё и harness-ограничение, см. оговорки.
- **Смешанная нагрузка 3×3k rps:** `/sleep/1000` почти выполняет цель (2.82–2.90k), `/sleep/250` — 2.36–2.78k, `/ok` страдает сильнее всего (2.20–2.61k); h11-конфигурации внизу таблиц.
- **zttp не обогнал httptools** в этих тестах; gunicorn с нативным ASGI-воркером конкурентен с uvloop-конфигурациями на `/ok`, но слабее на `/sleep/1000`.
- Все результаты — один прогон на одной VM с генератором нагрузки на тех же 4 vCPU; различия меньше ~3–5% считайте шумом (см. [ограничения](#ограничения-и-оговорки)).

## Что сравниваем

### Приложение

[`app/main.py`](app/main.py) — FastAPI с тремя `GET` эндпоинтами; ответ — `PlainTextResponse` (без pydantic-валидации и JSON-сериализации, чтобы измерять в основном сервер, а не фреймворк):

| endpoint | поведение |
|---|---|
| `/ok` | сразу отвечает `ok` |
| `/sleep/250` | `await asyncio.sleep(0.25)`, затем `ok` |
| `/sleep/1000` | `await asyncio.sleep(1)`, затем `ok` |

### Конфигурации

Все — ASGI, `127.0.0.1:8000`, 2 воркера. Полные команды и заметки: [`bench/CONFIGS.md`](bench/CONFIGS.md), исходник матрицы: [`bench/configs.py`](bench/configs.py).

| # | config | сервер | loop | HTTP-парсер | модель воркеров |
|--:|---|---|---|---|---|
| 1 | `uvicorn-asgi-asyncio-h11` | uvicorn | asyncio | h11 (pure Python) | 2 процесса (`--workers 2`) |
| 2 | `uvicorn-asgi-asyncio-httptools` | uvicorn | asyncio | httptools | 2 процесса |
| 3 | `uvicorn-asgi-uvloop-h11` | uvicorn | uvloop | h11 | 2 процесса |
| 4 | `uvicorn-asgi-uvloop-httptools` | uvicorn | uvloop | httptools | 2 процесса |
| 5 | `uvicorn-asgi-uvloop-zttp` | uvicorn | uvloop | zttp | 2 процесса |
| 6 | `uvicorn-asgi-zuvloop-httptools` | uvicorn | zuvloop | httptools | 2 процесса |
| 7 | `uvicorn-asgi-zuvloop-zttp` | uvicorn | zuvloop | zttp | 2 процесса |
| 8 | `granian-asgi-asyncio` | granian | asyncio | hyper (Rust), HTTP/1 | 2 процесса, 1 runtime-поток на воркер |
| 9 | `granian-asgi-uvloop` | granian | uvloop | hyper (Rust), HTTP/1 | то же |
| 10 | `granian-asgi-rloop` | granian | rloop | hyper (Rust), HTTP/1 | то же |
| 11 | `gunicorn-asgi-native-asyncio` | gunicorn 27 (`-k asgi`) | asyncio | gunicorn_h1c (picohttpparser) | 2 процесса, `--worker-connections 16384` |
| 12 | `gunicorn-asgi-native-uvloop` | gunicorn 27 (`-k asgi`) | uvloop | gunicorn_h1c | то же |
| 13 | `gunicorn-uvicorn-worker` | gunicorn + `UvicornWorker` | uvloop | httptools | 2 процесса gunicorn |
| 14 | `gunicorn-uvicorn-h11-worker` | gunicorn + `UvicornH11Worker` | asyncio | h11 | 2 процесса gunicorn |

Пример команды (остальные — в `bench/CONFIGS.md`):

```bash
.venv/bin/uvicorn --host 127.0.0.1 --port 8000 --workers 2 --backlog 16384 --no-access-log \
  --log-level warning --no-server-header --no-date-header --loop uvloop --http httptools app.main:app
```

**WSGI сознательно исключён.** FastAPI — ASGI-only; для запуска под WSGI потребовался бы мост `a2wsgi`, и тест измерял бы мост, а не сервер.

## Методика испытаний

### Стенд

| параметр | значение |
|---|---|
| CPU | Intel Xeon @ 2.30GHz, 4 vCPU (виртуальная машина) |
| ОС / ядро | Linux 6.18.44-fc-v1362, x86_64, glibc 2.39 |
| Python | 3.13.18 |
| ПО | fastapi 0.165.2, starlette 1.10.0, uvicorn 0.56.0, granian 2.8.10, gunicorn 27.0.1 (+gunicorn-h1c 0.6.14), uvicorn-worker 0.4.0, uvloop 0.23.0, rloop 0.5.0, zuvloop 0.0.22, zttp 0.0.36, httptools 0.9.0, h11 0.16.0 |
| Генератор нагрузки | k6 v1.4.2 (go1.25.4) |
| Лимиты | `nofile` 20000 (soft = hard), `net.core.somaxconn` 4096, `tcp_max_syn_backlog` 1024, `ip_local_port_range` 32768–60999 |

Значения взяты из `results/raw/*/meta.json` (записываются раннером при каждом прогоне). Backlog сервера задан 16384, но ядро ограничивает его `somaxconn` = 4096.

### Изоляция CPU

- Сервер запускается под `taskset -c 0,1` (ядра 0 и 1), ровно 2 воркера — по одному на ядро.
- k6 запускается под `taskset -c 2,3`.
- Генератор и сервер не делят ядра, но делят одну VM, память, loopback и сетевой стек ядра.

### Генератор нагрузки: k6 constant-arrival-rate

Используется executor `constant-arrival-rate` — **открытая модель**: k6 запускает новые запросы с заданной частотой (rps) независимо от того, ответил ли сервер на предыдущие. В закрытой модели (фиксированное число VU, каждый ждёт ответа) медленный сервер сам снижает нагрузку и «скрывает» свою деградацию (coordinated omission). В открытой модели перегруженный сервер видит ту же нагрузку, а недостающее проявляется как рост задержек, таймауты и `dropped_iterations`.

Параметры ([`k6/common.js`](k6/common.js)):

- **Размер пула VU** по формуле Литтла: `need = rate × expectedSec`, где ожидаемая задержка `/ok` = 0.05 с, `/sleep/250` = 0.30 с, `/sleep/1000` = 1.05 с. `maxVUs = min(20000, ceil(need × 1.3) + 100)`, `preAllocatedVUs = min(maxVUs, ceil(need × 1.1) + 50)`. Для `/sleep/1000` при 10k rps нужно ~10 500 одновременных запросов, поэтому пул ограничен и упирается в `maxVUs`.
- **Таймаут HTTP** — 10 с (`HTTP_TIMEOUT`); запрос дольше 10 с считается ошибкой.
- `discardResponseBodies: true` — тела ответов не читаются в память (экономия CPU генератора).
- Keep-alive включён (соединения переиспользуются), успешным считается только HTTP 200.
- Если k6 не может начать итерацию (нет свободного VU), она учитывается как `dropped_iterations`.

### Сценарии

Каждая фаза — 30 с постоянной нагрузки.

1. **sequential** — по одному эндпоинту за раз, **10 000 rps × 30 с**: сначала `/ok`, затем `/sleep/250`, затем `/sleep/1000` ([`k6/sequential.js`](k6/sequential.js)).
2. **mixed** — все три эндпоинта одновременно, **3 × 3 000 rps × 30 с** (суммарно 9 000 rps) ([`k6/mixed.js`](k6/mixed.js)).

Порядок для каждой конфигурации ([`bench/run.py`](bench/run.py)):

1. Старт сервера, ожидание готовности порта, **прогрев**: 5 с по 1000 rps на `/ok` + 2 с паузы.
2. Фаза `sequential_ok`, затем **cooldown** (10 с + ожидание, пока не закроются все ESTABLISHED-соединения на порт 8000, до 30 с).
3. **Перед каждой следующей фазой сервер перезапускается** и заново прогревается (5 с). Причина: перегруженный сервер оставляет очередь («backlog») мёртвых соединений, которые портят следующую фазу; перезапуск даёт каждой фазе чистое состояние.
4. Фазы `sequential_sleep_250`, `sequential_sleep_1000`, `mixed` по тому же принципу.

### Метрики

Считаются в [`bench/report.py`](bench/report.py) из summary k6 и сэмплера ресурсов (psutil, интервал 0.5 с).

| метрика | определение |
|---|---|
| `achieved_rps` | `http_reqs / 30 с` — завершённые запросы в секунду (включая ошибочные) |
| `success_rps` | `achieved_rps × (1 − error_rate)` — только успешные (HTTP 200) |
| error rate | доля `http_req_failed` (не-200, таймаут 10 с, reset) |
| `dropped_iterations` | итерации k6, которые не удалось начать вовремя (сервер не успевает или исчерпан `maxVUs`) |
| p50 / p90 / p99 / max | перцентили `http_req_duration` k6 (мс), всего за фазу |
| server CPU | среднее по сэмплам суммарного CPU% всего дерева процессов сервера; 100% = одно ядро, **200% = оба ядра заняты полностью** |
| k6 CPU | то же для процесса k6 (он тоже на 2 ядрах; ~200% = генератор насыщен) |
| RSS | максимум суммарного RSS дерева процессов сервера, МБ |

### Флаги, общие для всех серверов

2 воркера, listen backlog 16384, access log выключен, log level warning, keep-alive включён (uvicorn/gunicorn — 5 с по умолчанию), только HTTP/1.1 (у granian `--http 1`). У gunicorn `--timeout 120`, чтобы арбитр не убивал загруженные воркеры.

Сравнение не строго like-for-like: у uvicorn отключены `Server` и `Date` заголовки (`--no-server-header --no-date-header`), а gunicorn и granian отключить их не могут, поэтому у них чуть больше работы на ответ.

## Результаты

Таблицы отсортированы по `success rps`; `server CPU` — средний % по дереву процессов сервера (макс. 200). В mixed-сценарии сервер один на все три эндпоинта, поэтому колонка CPU в трёх таблицах одной конфигурации одинакова (это CPU всего сервера за фазу). Полные данные (p90, max, RSS, k6 CPU): [`results/RESULTS.md`](results/RESULTS.md), [`results/summary.csv`](results/summary.csv), сырые данные: `results/raw/<config>/`.

### Sequential (10 000 rps на эндпоинт)

#### sequential `/ok` (target 10,000 rps)

| # | config | success rps | err % | dropped | p50 ms | p99 ms | server CPU % |
|--:|---|--:|--:|--:|--:|--:|--:|
| 1 | `uvicorn-asgi-uvloop-httptools` | 9,938 | 0.00 | 1,851 | 0.2 | 55.1 | 95 |
| 2 | `uvicorn-asgi-asyncio-httptools` | 9,888 | 0.00 | 3,348 | 0.2 | 61.2 | 100 |
| 3 | `gunicorn-asgi-native-uvloop` | 9,879 | 0.00 | 3,641 | 0.2 | 66.2 | 105 |
| 4 | `uvicorn-asgi-zuvloop-httptools` | 9,853 | 0.00 | 4,419 | 0.2 | 66.0 | 82 |
| 5 | `gunicorn-asgi-native-asyncio` | 9,843 | 0.00 | 4,701 | 0.2 | 67.0 | 113 |
| 6 | `gunicorn-uvicorn-worker` | 9,834 | 0.00 | 4,644 | 0.2 | 65.9 | 97 |
| 7 | `uvicorn-asgi-asyncio-h11` | 9,804 | 0.00 | 5,887 | 0.7 | 69.2 | 152 |
| 8 | `gunicorn-uvicorn-h11-worker` | 9,803 | 0.00 | 5,916 | 0.6 | 78.7 | 153 |
| 9 | `granian-asgi-rloop` | 9,789 | 0.00 | 6,330 | 0.5 | 71.1 | 118 |
| 10 | `uvicorn-asgi-uvloop-h11` | 9,773 | 0.00 | 6,815 | 0.5 | 85.9 | 144 |
| 11 | `granian-asgi-uvloop` | 9,762 | 0.00 | 7,138 | 0.5 | 70.5 | 121 |
| 12 | `granian-asgi-asyncio` | 9,693 | 0.00 | 9,218 | 0.6 | 81.6 | 124 |
| 13 | `uvicorn-asgi-zuvloop-zttp` | 9,687 | 0.00 | 8,972 | 0.3 | 76.1 | 87 |
| 14 | `uvicorn-asgi-uvloop-zttp` | 9,644 | 0.00 | 10,699 | 0.3 | 81.9 | 98 |

![rps](results/charts/sequential_ok_rps.png) ![p99](results/charts/sequential_ok_p99.png)

#### sequential `/sleep/250` (target 10,000 rps)

| # | config | success rps | err % | dropped | p50 ms | p99 ms | server CPU % |
|--:|---|--:|--:|--:|--:|--:|--:|
| 1 | `granian-asgi-rloop` | 9,019 | 0.00 | 29,431 | 262.2 | 683.3 | 124 |
| 2 | `gunicorn-uvicorn-worker` | 9,000 | 0.00 | 29,992 | 279.6 | 725.9 | 131 |
| 3 | `granian-asgi-asyncio` | 8,951 | 0.00 | 31,481 | 277.8 | 692.3 | 139 |
| 4 | `granian-asgi-uvloop` | 8,823 | 0.00 | 34,259 | 284.9 | 784.2 | 137 |
| 5 | `uvicorn-asgi-asyncio-httptools` | 8,811 | 0.00 | 35,659 | 286.9 | 696.8 | 134 |
| 6 | `uvicorn-asgi-uvloop-h11` | 8,744 | 0.00 | 37,689 | 335.6 | 752.4 | 166 |
| 7 | `uvicorn-asgi-uvloop-httptools` | 8,717 | 0.00 | 38,494 | 296.3 | 775.6 | 136 |
| 8 | `uvicorn-asgi-zuvloop-httptools` | 8,686 | 0.00 | 39,413 | 299.2 | 755.8 | 129 |
| 9 | `gunicorn-asgi-native-uvloop` | 8,666 | 0.00 | 40,029 | 335.6 | 756.3 | 153 |
| 10 | `uvicorn-asgi-uvloop-zttp` | 8,620 | 0.00 | 41,396 | 312.2 | 766.3 | 137 |
| 11 | `uvicorn-asgi-zuvloop-zttp` | 8,620 | 0.00 | 41,406 | 290.8 | 724.1 | 126 |
| 12 | `gunicorn-asgi-native-asyncio` | 8,548 | 0.00 | 43,140 | 344.1 | 753.9 | 154 |
| 13 | `gunicorn-uvicorn-h11-worker` | 8,055 | 0.00 | 58,352 | 412.2 | 765.7 | 171 |
| 14 | `uvicorn-asgi-asyncio-h11` | 7,858 | 0.00 | 64,257 | 431.4 | 858.8 | 174 |

![rps](results/charts/sequential_sleep_250_rps.png) ![p99](results/charts/sequential_sleep_250_p99.png)

#### sequential `/sleep/1000` (target 10,000 rps)

| # | config | success rps | err % | dropped | p50 ms | p99 ms | server CPU % |
|--:|---|--:|--:|--:|--:|--:|--:|
| 1 | `granian-asgi-uvloop` | 8,387 | 0.00 | 48,402 | 1,154.2 | 2,267.6 | 134 |
| 2 | `granian-asgi-rloop` | 8,175 | 0.00 | 48,829 | 1,112.6 | 2,481.1 | 119 |
| 3 | `granian-asgi-asyncio` | 8,003 | 0.00 | 59,916 | 1,241.4 | 2,777.8 | 130 |
| 4 | `uvicorn-asgi-asyncio-httptools` | 7,878 | 0.00 | 63,654 | 1,363.4 | 2,465.6 | 144 |
| 5 | `uvicorn-asgi-zuvloop-zttp` | 7,478 | 0.00 | 68,767 | 1,426.2 | 2,569.6 | 133 |
| 6 | `uvicorn-asgi-uvloop-zttp` | 7,460 | 0.00 | 76,205 | 1,440.1 | 2,452.2 | 145 |
| 7 | `uvicorn-asgi-zuvloop-httptools` | 7,449 | 0.00 | 76,528 | 1,439.9 | 2,474.0 | 128 |
| 8 | `gunicorn-uvicorn-worker` | 7,442 | 0.00 | 67,492 | 1,424.8 | 2,444.8 | 134 |
| 9 | `uvicorn-asgi-uvloop-httptools` | 7,401 | 0.00 | 77,960 | 1,427.4 | 2,819.9 | 137 |
| 10 | `gunicorn-asgi-native-uvloop` | 7,164 | 0.71 | 83,536 | 1,571.2 | 3,047.9 | 132 |
| 11 | `uvicorn-asgi-uvloop-h11` | 6,794 | 0.00 | 96,166 | 1,707.6 | 2,862.8 | 156 |
| 12 | `gunicorn-asgi-native-asyncio` | 6,560 | 0.00 | 103,204 | 1,844.1 | 3,005.4 | 157 |
| 13 | `gunicorn-uvicorn-h11-worker` | 6,507 | 0.00 | 104,792 | 1,878.5 | 2,725.9 | 156 |
| 14 | `uvicorn-asgi-asyncio-h11` | 6,338 | 0.00 | 109,873 | 1,895.5 | 3,266.1 | 158 |

![rps](results/charts/sequential_sleep_1000_rps.png) ![p99](results/charts/sequential_sleep_1000_p99.png)


### Mixed (3 × 3 000 rps одновременно)

#### mixed `/ok` (target 3,000 rps)

| # | config | success rps | err % | dropped | p50 ms | p99 ms | server CPU % |
|--:|---|--:|--:|--:|--:|--:|--:|
| 1 | `uvicorn-asgi-asyncio-httptools` | 2,612 | 0.00 | 11,628 | 2.0 | 361.5 | 130 |
| 2 | `granian-asgi-uvloop` | 2,595 | 0.00 | 12,138 | 1.8 | 376.7 | 127 |
| 3 | `gunicorn-uvicorn-worker` | 2,585 | 0.00 | 12,446 | 1.5 | 363.9 | 120 |
| 4 | `uvicorn-asgi-zuvloop-httptools` | 2,553 | 0.00 | 13,612 | 1.9 | 362.3 | 118 |
| 5 | `uvicorn-asgi-uvloop-h11` | 2,542 | 0.00 | 13,741 | 27.3 | 394.2 | 162 |
| 6 | `gunicorn-asgi-native-uvloop` | 2,531 | 0.00 | 14,077 | 9.3 | 375.6 | 143 |
| 7 | `uvicorn-asgi-uvloop-httptools` | 2,527 | 0.00 | 14,200 | 1.2 | 419.8 | 116 |
| 8 | `uvicorn-asgi-uvloop-zttp` | 2,524 | 0.00 | 14,293 | 5.0 | 388.3 | 132 |
| 9 | `granian-asgi-asyncio` | 2,511 | 0.00 | 14,662 | 5.9 | 394.4 | 137 |
| 10 | `uvicorn-asgi-zuvloop-zttp` | 2,497 | 0.00 | 15,066 | 3.4 | 352.4 | 122 |
| 11 | `granian-asgi-rloop` | 2,492 | 0.00 | 15,231 | 3.2 | 415.8 | 127 |
| 12 | `gunicorn-asgi-native-asyncio` | 2,437 | 0.00 | 16,898 | 23.4 | 376.8 | 156 |
| 13 | `gunicorn-uvicorn-h11-worker` | 2,356 | 0.00 | 19,316 | 54.5 | 365.0 | 166 |
| 14 | `uvicorn-asgi-asyncio-h11` | 2,202 | 0.00 | 23,946 | 71.4 | 441.9 | 168 |

![rps](results/charts/mixed_ok_rps.png) ![p99](results/charts/mixed_ok_p99.png)

#### mixed `/sleep/250` (target 3,000 rps)

| # | config | success rps | err % | dropped | p50 ms | p99 ms | server CPU % |
|--:|---|--:|--:|--:|--:|--:|--:|
| 1 | `granian-asgi-uvloop` | 2,784 | 0.00 | 6,478 | 256.9 | 675.5 | 127 |
| 2 | `uvicorn-asgi-asyncio-httptools` | 2,770 | 0.00 | 6,863 | 266.0 | 694.0 | 130 |
| 3 | `gunicorn-asgi-native-uvloop` | 2,734 | 0.00 | 7,974 | 288.8 | 710.9 | 143 |
| 4 | `gunicorn-uvicorn-worker` | 2,726 | 0.00 | 8,218 | 268.8 | 712.7 | 120 |
| 5 | `uvicorn-asgi-uvloop-httptools` | 2,713 | 0.00 | 8,625 | 264.2 | 734.6 | 116 |
| 6 | `uvicorn-asgi-uvloop-zttp` | 2,709 | 0.00 | 8,726 | 282.8 | 799.9 | 132 |
| 7 | `uvicorn-asgi-zuvloop-httptools` | 2,701 | 0.00 | 8,967 | 270.7 | 770.2 | 118 |
| 8 | `granian-asgi-asyncio` | 2,676 | 0.00 | 9,712 | 271.2 | 708.3 | 137 |
| 9 | `granian-asgi-rloop` | 2,650 | 0.00 | 10,488 | 263.1 | 736.7 | 127 |
| 10 | `uvicorn-asgi-uvloop-h11` | 2,650 | 0.00 | 10,509 | 344.4 | 771.2 | 162 |
| 11 | `uvicorn-asgi-zuvloop-zttp` | 2,623 | 0.00 | 11,340 | 276.5 | 722.3 | 122 |
| 12 | `gunicorn-asgi-native-asyncio` | 2,606 | 0.00 | 11,813 | 345.7 | 802.9 | 156 |
| 13 | `gunicorn-uvicorn-h11-worker` | 2,463 | 0.00 | 16,115 | 401.3 | 820.4 | 166 |
| 14 | `uvicorn-asgi-asyncio-h11` | 2,359 | 0.00 | 19,231 | 428.1 | 946.9 | 168 |

![rps](results/charts/mixed_sleep_250_rps.png) ![p99](results/charts/mixed_sleep_250_p99.png)

#### mixed `/sleep/1000` (target 3,000 rps)

| # | config | success rps | err % | dropped | p50 ms | p99 ms | server CPU % |
|--:|---|--:|--:|--:|--:|--:|--:|
| 1 | `gunicorn-uvicorn-worker` | 2,904 | 0.00 | 2,878 | 1,021.6 | 1,504.9 | 120 |
| 2 | `granian-asgi-uvloop` | 2,900 | 0.00 | 2,996 | 1,011.1 | 1,430.5 | 127 |
| 3 | `granian-asgi-asyncio` | 2,892 | 0.00 | 3,237 | 1,030.4 | 1,498.1 | 137 |
| 4 | `uvicorn-asgi-zuvloop-zttp` | 2,889 | 0.00 | 3,323 | 1,056.2 | 1,480.9 | 122 |
| 5 | `granian-asgi-rloop` | 2,882 | 0.00 | 3,547 | 1,020.8 | 1,540.6 | 127 |
| 6 | `uvicorn-asgi-uvloop-httptools` | 2,880 | 0.00 | 3,609 | 1,021.1 | 1,485.9 | 116 |
| 7 | `gunicorn-asgi-native-uvloop` | 2,872 | 0.00 | 3,840 | 1,042.2 | 1,510.3 | 143 |
| 8 | `uvicorn-asgi-uvloop-zttp` | 2,866 | 0.00 | 4,024 | 1,046.6 | 1,579.2 | 132 |
| 9 | `gunicorn-uvicorn-h11-worker` | 2,859 | 0.00 | 4,220 | 1,143.9 | 1,568.9 | 166 |
| 10 | `uvicorn-asgi-asyncio-httptools` | 2,854 | 0.00 | 4,376 | 1,025.4 | 1,491.5 | 130 |
| 11 | `gunicorn-asgi-native-asyncio` | 2,842 | 0.00 | 4,748 | 1,092.7 | 1,579.4 | 156 |
| 12 | `uvicorn-asgi-zuvloop-httptools` | 2,829 | 0.00 | 5,128 | 1,033.8 | 1,553.3 | 118 |
| 13 | `uvicorn-asgi-asyncio-h11` | 2,822 | 0.00 | 5,340 | 1,216.0 | 1,650.2 | 168 |
| 14 | `uvicorn-asgi-uvloop-h11` | 2,822 | 0.00 | 5,353 | 1,111.5 | 1,540.7 | 162 |

![rps](results/charts/mixed_sleep_1000_rps.png) ![p99](results/charts/mixed_sleep_1000_p99.png)


## Анализ и выводы

Все утверждения ниже проверены по `results/summary.csv`; при разнице в единицы процентов см. раздел об ограничениях (один прогон).

**`/ok` @ 10k rps.** Все конфигурации дают 9 644–9 938 rps (96–99% цели), разница между первой и последней — около 3%, что на уровне шума. Различает конфигурации не rps, а стоимость: `uvicorn-asgi-zuvloop-httptools` — 82% CPU, `uvicorn-asgi-uvloop-httptools` — 95%, `gunicorn-uvicorn-worker` — 97%, granian — 118–124%, а h11-конфигурации — 143–153% (`uvicorn-asgi-uvloop-h11` 144, `uvicorn-asgi-asyncio-h11` 152, `gunicorn-uvicorn-h11-worker` 153). Медианная задержка у h11 — 0.5–0.7 мс против 0.2 мс у httptools. Практический вывод для `/ok`: вопрос не «кто быстрее», а «сколько CPU стоит обслужить 10k rps».

**h11 — самый дорогой выбор.** Для uvicorn и `gunicorn-uvicorn-h11-worker` pure-Python парсер h11 стабильно даёт максимум CPU и худшие хвосты. На sequential `/sleep/250` две h11-asyncio конфигурации — последние (7 858 и 8 055 rps против 8.5–9.0k у остальных), на `/sleep/1000` три h11-конфигурации в нижней части (6 338, 6 507, 6 794 rps; httptools-конфигурации — 7 401–7 878), в mixed `/ok` `uvicorn-asgi-asyncio-h11` — последний (2 202 rps, p50 71 мс против ~1–2 мс у httptools). Смена loop'а при фиксированном httptools меняет результат на единицы процентов (например `/ok`: 9 888 asyncio против 9 938 uvloop; `/sleep/250`: 8 811 против 8 717, то есть asyncio даже выше), а смена h11 на httptools — на 10% и больше по CPU и rps. Для uvicorn парсер важнее loop'а.

**`/sleep/*` @ 10k rps.** Ни одна конфигурация не выдерживает 10k rps (sequential `/sleep/250`: 7.9–9.0k, `/sleep/1000`: 6.3–8.4k). Для `/sleep/1000` нужно ~10 500 одновременных запросов; ограничивают планирование тысяч таймеров и соединений в event loop'е и лимиты генератора (`maxVUs`, `nofile`). Granian лидирует: на `/sleep/1000` все три его варианта — в тройке лучших (8 387 uvloop, 8 175 rloop, 8 003 asyncio) против ≤7 878 у остальных; на `/sleep/250` в топ-4 входят три granian-конфигурации и `gunicorn-uvicorn-worker` (9 019 rloop — первое место). Цена — память (RSS на `/sleep/1000` ~570–590 МБ против 440–460 МБ у uvicorn). p50 заметно выше номинальных 250/1000 мс (например 262–431 мс на `/sleep/250`, 1 113–1 896 мс на `/sleep/1000`) — это серверная и клиентская очередь: запросы ждут обработки, пока очередь растёт.

**Mixed 3×3k.** Цель выполнена не одинаково для эндпоинтов: `/sleep/1000` — 2 822–2 904 rps (94–97%), `/sleep/250` — 2 359–2 784 (79–93%), `/ok` — 2 202–2 612 (73–87%). Самый чувствительный здесь именно `/ok`: быстрые запросы стоят в одной очереди планировщика с тысячами таймеров, p50 у h11-конфигураций 27–71 мс против 1–2 мс у uvicorn+httptools (и uvicorn+zuvloop-httptools). Разница между верхними конфигурациями (uvicorn+httptools, granian-uvloop, gunicorn-uvicorn-worker) небольшая; внизу стабильно h11-конфигурации.

**Event loop'ы (asyncio / uvloop / zuvloop / rloop).** Отличия скромные и непоследовательные между сценариями. У granian на `/ok` порядок rloop 9 789 > uvloop 9 762 > asyncio 9 693, на `/sleep/250` rloop 9 019 > asyncio 8 951 > uvloop 8 823, на `/sleep/1000` uvloop 8 387 > rloop 8 175 > asyncio 8 003. У uvicorn+httptools zuvloop против uvloop: 9 853 против 9 938 (`/ok`), 8 686 против 8 717 (`/sleep/250`), 7 449 против 7 401 (`/sleep/1000`) — паритет; zuvloop заметно экономнее по CPU только на sequential `/ok` (82% против 95%). Устойчивого лидера среди loop'ов эти данные не показывают.

**zttp.** `uvloop+zttp` и `zuvloop+zttp` не обогнали httptools: sequential `/ok` 9 644 и 9 687 против 9 938 и 9 853; `/sleep/250` 8 620 против 8 717/8 686; на `/sleep/1000` на уровне (7 460/7 478 против 7 401/7 449). Выигрыша по CPU тоже нет (87–98% против 82–95%).

**Gunicorn.** Нативный ASGI-воркер на uvloop конкурентен: 9 879 на `/ok` (3-е место), 8 666 на `/sleep/250`; но на `/sleep/1000` отстаёт от uvicorn+uvloop+httptools (7 164 против 7 401 успешных rps) и вариант на asyncio хуже (6 560). `gunicorn-uvicorn-worker` близок к `uvicorn-asgi-uvloop-httptools`, что ожидаемо (тот же стек). Единственная заметная ошибка во всём прогоне — 0,71% таймаутов у `gunicorn-asgi-native-uvloop` на sequential `/sleep/1000` (max 9.5 с); ещё одна единичная ошибка (0,004%) у `uvicorn-asgi-uvloop-h11` на том же эндпоинте (max 10 с).

## Ограничения и оговорки

- **Одна VM на 4 vCPU.** Сервер и генератор нагрузки делят хост, память и loopback. Результаты относятся к этому окружению.
- **k6 близок к насыщению.** Средний CPU k6 — 103–140% из 200%, пики до ~200% (макс. 203%). На `/ok` результаты частично ограничены генератором, а не сервером; поэтому рост rps выше ~9.9k на этом стенде недостижим.
- **Лимиты harness'а.** `maxVUs` ≤ 20000 и `nofile` 20000: часть `dropped_iterations` на sleep-эндпоинтах (особенно `/sleep/1000` @ 10k rps) вызвана лимитом самого стенда, а не только серверами.
- **30-секундные запуски, один прогон на конфигурацию.** Повторов и оценки дисперсии нет; различия менее ~3–5% считайте шумом. Порядок конфигураций внутри близких групп не устойчив.
- **Loopback**, HTTP/1.1 only (без TLS, HTTP/2, сетевых задержек).
- **Крошечное приложение:** без БД, внешних вызовов, JSON-сериализации и middleware; реальные приложения сильнее нагружают приложение и меньше — сервер.
- Не строго like-for-like: у uvicorn отключены `Server`/`Date` заголовки, у gunicorn и granian — нет; keep-alive и модели воркеров у серверов различаются.
- В mixed-сценарии CPU/RSS измеряются для сервера целиком и не разделяются по эндпоинтам.

## Как воспроизвести

```bash
uv sync                          # окружение .venv (Python 3.13)
scripts/install_k6.sh            # k6 в ./tools/k6 (K6_VERSION=v1.4.2 по умолчанию)
python -m bench.smoke            # дымовой тест всех 14 конфигураций ([--only NAME] [--port N])
.venv/bin/python bench/run.py    # полный прогон -> results/raw/
.venv/bin/python bench/report.py # results/RESULTS.md, results/summary.csv, results/charts/*.png
```

Флаги `bench/run.py`:

| флаг | по умолчанию | назначение |
|---|---|---|
| `--only` | все | конфигурации через запятую |
| `--scenarios` | `sequential,mixed` | какие сценарии запускать |
| `--duration` | `30s` | длительность каждой фазы |
| `--rate` | `10000` | целевой rps на эндпоинт в sequential |
| `--rate-each` | `3000` | целевой rps на эндпоинт в mixed |
| `--cooldown` | `10` | пауза между фазами, с |
| `--out` | `results/raw` | каталог сырых данных |
| `--configs-file` | — | альтернативный файл с конфигурациями (для тестов) |

Перед запуском убедитесь, что порт 8000 свободен и `ulimit -n` ≥ 20000 (раннер записывает фактические лимиты в `meta.json`).

**Как повысить достоверность:**

- вынести генератор нагрузки на отдельную машину (или хотя бы выделить ему больше ядер);
- несколько повторов каждой конфигурации и сравнение медиан/разброса;
- поднять `nofile`, `somaxconn`, `tcp_max_syn_backlog` и `maxVUs` выше требований `/sleep/1000`;
- более длительные прогоны (минуты), прогон в случайном порядке конфигураций;
- добавить тяжёлые эндпоинты (JSON, БД), HTTP/2 и TLS.

## Структура репозитория

```
app/main.py            FastAPI-приложение (3 эндпоинта)
bench/configs.py       матрица конфигураций серверов
bench/CONFIGS.md       команды и заметки по конфигурациям
bench/run.py           раннер: старт сервера, k6, сэмплер ресурсов
bench/report.py        сбор результатов: RESULTS.md, summary.csv, графики
bench/smoke.py         дымовой тест конфигураций
k6/common.js           общая логика k6 (эндпоинты, VU sizing, summary)
k6/sequential.js       один эндпоинт за раз
k6/mixed.js            три эндпоинта одновременно
scripts/install_k6.sh  установка k6 в tools/
results/raw/           сырые данные по каждой конфигурации (meta.json, k6 summary, ресурсы, логи)
results/summary.csv    сводная таблица
results/RESULTS.md     подробные таблицы
results/charts/        графики rps и p99 по сценариям и эндпоинтам
pyproject.toml, uv.lock  зависимости
```
