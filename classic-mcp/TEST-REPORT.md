# Отчёт о тестировании 0.5.11

Дата: 22 декабря 2026.

## Где проверялось

| Среда | Что запускалось |
| --- | --- |
| Windows Server 2025, сборка 26100 (машина GitHub Actions) | Всё, что ниже |
| Windows Server 2022, сборка 20348 (машина GitHub Actions) | Всё, что ниже |
| Linux | Программные тесты и побайтовая сверка упаковщика с версией 0.5.10 |
| **Ваш ноутбук, Windows 11, сборка 26300** | **Не проверялось.** Запустите `08-full-test.cmd` |
| **Физический iPad 1** | **Не проверялось** |

Песочница, сеть и компилятор проверены на настоящем ядре Windows, это не симуляция. Но это серверные выпуски Windows, а не ваша Windows 11 Home, поэтому решает результат на вашем компьютере. Журналы: https://github.com/Drakkkkon/maymani/actions?query=branch%3Aclassic-mcp-0511

## Итог

| Набор | Проведено | Прошло | Ошибок | Не проведено |
| --- | --- | --- | --- | --- |
| Проверка безопасности, 26100 | 48 | 48 | 0 | 0 |
| Проверка безопасности, 20348 | 48 | 48 | 0 | 0 |
| Программные тесты, Windows (каждая) | 69 | 69 | 0 | 1 |
| Программные тесты, Linux | 70 | 70 | 0 | 0 |

Не проведён на Windows `test_not_windows_blocks`: он проверяет, что вне Windows сборка закрыта.

Из 48 строк две справочные (`createprocessw_note`, `winsock_note`): они записывают код ошибки и ничего не доказывают.

## Проверка безопасности, Windows 26100

| Проверка | Статус | Чем проверено |
| --- | --- | --- |
| `48` | PASS | · FAIL 0 · ERROR 0 · NOT_RUN 0 |
| `toolchain_pinned` | PASS | SHA-256 zig.exe и заголовков |
| `control_outside_tcp4` | PASS | AFD без песочницы → свой сервер |
| `control_outside_tcp6` | PASS | AFD без песочницы → свой сервер |
| `control_outside_udp4` | PASS | AFD без песочницы → свой сервер |
| `control_outside_udp6` | PASS | AFD без песочницы → свой сервер |
| `ordinary_appcontainer_control` | PASS | обычный AppContainer, тот же SID и файлы |
| `winsock_denied_in_appcontainer` | PASS | Winsock в AppContainer без capabilities: WSAStartup и socket успешны, connect отказан · код 10060 |
| `native_startup` | PASS | EXE без зависимостей в LPAC |
| `appcontainer` | PASS | TokenIsAppContainer + SID контейнера (хост и сам процесс) |
| `lpac_token` | PASS | атрибут WIN://NOALLAPPPKG + решение ядра AccessCheck для AC и S-1-15-2-2 · код 87 |
| `no_capabilities` | PASS | TokenCapabilities = 0 |
| `low_integrity` | PASS | TokenIntegrityLevel = S-1-16-4096 |
| `lpac_effective` | PASS | файл для ALL APPLICATION PACKAGES закрыт, для ALL RESTRICTED APPLICATION PACKAGES открыт · код 5 |
| `private_read_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `private_write_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `traversal_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `reparse_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `other_project_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `input_write_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `sdk_write_denied` | PASS | CreateFileW из LPAC → ERROR_ACCESS_DENIED · код 5 |
| `input_and_sdk_readable` | PASS | CreateFileW из LPAC, чтение |
| `output_write` | PASS | создание файла в output + чтение хостом |
| `in_job` | PASS | IsProcessInJob |
| `child_started` | PASS | NtCreateUserProcess с токеном родителя |
| `child_lpac` | PASS | хост сам проверил токен живого дочернего процесса |
| `child_in_job` | PASS | IsProcessInJob для нашего Job |
| `child_isolated` | PASS | те же проверки файлов и TCP из дочернего процесса |
| `createprocessw_note` | PASS | справочно: CreateProcessW · код 5 · CreateProcessW в LPAC без capabilities не читает реестр AppCertDlls (ошибка 5 ожидаема); компилятору дочерние процессы не нужны |
| `network_tcp4_denied` | PASS | ядро AFD напрямую, свой сервер, сверка приёма · этап afd_stage_1 · код 0xc0000022 |
| `network_tcp6_denied` | PASS | ядро AFD напрямую, свой сервер, сверка приёма · этап afd_stage_1 · код 0xc0000022 |
| `network_udp4_denied` | PASS | ядро AFD напрямую, свой сервер, сверка приёма · этап afd_stage_1 · код 0xc0000022 |
| `network_udp6_denied` | PASS | ядро AFD напрямую, свой сервер, сверка приёма · этап afd_stage_1 · код 0xc0000022 |
| `network_external_denied` | PASS | адрес 192.0.2.1 (RFC 5737): отказ политики в песочнице, другой исход снаружи · этап afd_connect · код 0xc0000022 |
| `legacy_transport_denied` | PASS | сетевой адрес через \Device\Udp, Tcp, RawIp; код снаружи/внутри udp:c0000022/c0000022 tcp:c0000022/c0000022 udp6:c0000022/c0000022 tcp6:c0000022/c0000022 raw:c0000022/c0000022 · код 0xc0000022 |
| `winsock_note` | PASS | справочно: Winsock в LPAC · код 10107 · 10107 = каталог Winsock в реестре закрыт для LPAC; доказательством изоляции не считается |
| `dns_denied` | PASS | DnsQuery_W для имени .invalid (снаружи код 9003) · код 87 |
| `hung_process_killed` | PASS | тайм-аут 2 с → TerminateJobObject |
| `orphan_killed` | PASS | родитель вышел, дочерний завис → Job очищен |
| `compiler_job_single_process` | PASS | ActiveProcessLimit = 1, как у компилятора |
| `fixtures_unchanged` | PASS | побайтовое сравнение |
| `zig_starts` | PASS | zig clang внутри LPAC, один процесс |
| `armv7_object` | PASS | объект ARM с инструкциями ARMv7 movw/movt |
| `armv7_link` | PASS | zig ld.lld: ELF EXEC, ARM, точка входа 0x2000 |
| `test_ipa` | PASS | полный цикл: C → Mach-O ARMv7 → IPA, проверка хешей, версии iOS и библиотек |
| `compiler_error_reported` | PASS | намеренная ошибка в C |
| `cleanup` | PASS | профиль, ACL и папка запуска удалены |
| `host_crash_kills_child` | PASS | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, хост завершён аварийно |
| `crash_cleanup` | PASS | журнал ledger: профиль, ACL и папка убраны |

## Полная цепочка на Windows

Синтетический проект в новой временной папке. Прошло на обеих системах:

- установка поверх 0.5.10 через `01-install.cmd`, путь с пробелом, встроенный Python 3.12;
- ответ «Нет» и отсутствие ответа в окне Windows: ничего не установлено;
- `08-full-test.cmd` и `07-test-lpac.cmd`: код 0;
- сборка без сеанса: отказ;
- ошибка в C: получены номер строки и текст, затем откат кода вторым клиентом и успешная сборка;
- IPA тестового приложения одинаков на обеих системах, SHA-256 `0ea4ecf93791bea0151f7449021363532e686a62e90dc08f6f885d646c9d5c65`;
- отмена во время проверки песочницы, истечение часа, итоговый отчёт;
- изменение одного байта программы закрывает сборку;
- автозапуск включён и выключен, откат на 0.5.10 байт в байт.

Время сборки вместе с проверкой песочницы: около 11 секунд.

## Не проверено

- Работа на вашем ноутбуке и сборка настоящей «Фотопочты»: её исходника у меня не было.
- Запуск IPA на iPad. Проверены только структура, архитектура, версия iOS, список библиотек и подпись.
- Подключение настоящих Claude Desktop, Claude Code, Claude Web и ChatGPT, а также вашего туннеля. Работал тестовый клиент.
- Непрерывный реальный час: истечение проверено переводом срока сеанса.
- Перезагрузка компьютера во время сборки.
