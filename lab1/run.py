#!/usr/bin/env python3
"""Generate deterministic Promela traces and check their LTL properties with SPIN."""

from __future__ import annotations

import argparse
from datetime import datetime
import fnmatch
import json
import math
from pathlib import Path
import re
import shutil
from string import Template
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
SAFE_NAME = re.compile(r"[a-z][a-z0-9_]*\Z")
SAFE_ID = re.compile(r"[0-9]+\.[0-9]+\Z")
RESERVED = {
    "active", "assert", "atomic", "bit", "bool", "break", "byte", "chan",
    "d_step", "do", "else", "empty", "enabled", "eval", "false", "fi", "full",
    "goto", "hidden", "if", "init", "inline", "int", "len", "ltl", "mtype",
    "never", "nempty", "nfull", "od", "of", "pc_value", "pid", "printf",
    "priority", "proctype", "provided", "run", "short", "show", "skip",
    "timeout", "trace", "true", "typedef", "unless", "unsigned", "xr", "xs",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_task(task: dict, source: str = "task") -> dict:
    """Reject ambiguous test inputs before invoking the external tools."""
    require(isinstance(task, dict), f"{source}: задание должно быть объектом JSON")
    task_id = task.get("id")
    require(isinstance(task_id, str) and bool(SAFE_ID.fullmatch(task_id)),
            f"{source}: id должен иметь вид 1.1")
    for key in ("title", "formula", "explanation"):
        require(isinstance(task.get(key), str) and bool(task[key].strip()),
                f"{source}: необходимо непустое поле {key}")
    predicates = task.get("predicates")
    require(isinstance(predicates, list) and len(predicates) in (1, 2),
            f"{source}: нужен один или два предиката")
    require(all(isinstance(p, str) and SAFE_NAME.fullmatch(p) and p not in RESERVED
                for p in predicates), f"{source}: недопустимое имя предиката")
    require(len(set(predicates)) == len(predicates), f"{source}: предикаты повторяются")
    tests = task.get("tests")
    require(isinstance(tests, list) and bool(tests), f"{source}: список tests пуст")
    names = set()
    for test in tests:
        require(isinstance(test, dict), f"{source}: тест должен быть объектом")
        name = test.get("name")
        require(isinstance(name, str) and bool(SAFE_NAME.fullmatch(name)),
                f"{source}: имя теста должно содержать a-z, 0-9 и _")
        require(name not in names, f"{source}: повторное имя теста {name}")
        names.add(name)
        require(type(test.get("expected")) is bool,
                f"{source}/{name}: expected должен быть true или false")
        require(isinstance(test.get("note"), str) and bool(test["note"].strip()),
                f"{source}/{name}: требуется объяснение note")
        for section in ("prefix", "loop"):
            states = test.get(section)
            require(isinstance(states, list) and bool(states),
                    f"{source}/{name}: {section} должен содержать хотя бы одно состояние")
            for index, state in enumerate(states):
                location = f"{source}/{name}/{section}[{index}]"
                require(isinstance(state, dict) and set(state) == set(predicates),
                        f"{location}: укажите значения всех и только используемых предикатов")
                require(all(type(value) in (bool, int) and value in (0, 1)
                            for value in state.values()), f"{location}: допустимы только 0 и 1")
    return task


def load_tasks(folder: Path) -> list[dict]:
    files = sorted(folder.glob("*.json"))
    require(bool(files), f"В {folder} нет файлов заданий *.json")
    tasks, ids = [], set()
    for path in files:
        task = validate_task(json.loads(path.read_text(encoding="utf-8")), str(path))
        require(task["id"] not in ids, f"Повторный id задания: {task['id']}")
        ids.add(task["id"])
        tasks.append(task)
    return tasks


def state_text(state: dict, predicates: list[str]) -> str:
    return ", ".join(f"{p}={int(state[p])}" for p in predicates)


def generate_model(task: dict, test: dict, template: str) -> str:
    predicates = task["predicates"]
    declarations = "\n".join(f"bool {p} = {int(test['prefix'][0][p])};" for p in predicates)

    def step(state: dict, label: str) -> str:
        assignments = " ".join(f"{p} = {int(state[p])};" for p in predicates)
        values = ", ".join(f"{p}=%d" for p in predicates)
        trace = f'printf("TRACE {label}: {values}\\n", {", ".join(predicates)});'
        # One d_step is one observable transition, including simultaneous updates.
        return f"d_step {{ {assignments} {trace} }}"

    body = ["    " + step(state, f"prefix[{i}]")
            for i, state in enumerate(test["prefix"][1:], 1)]
    # The first statement is the only guard: there is no additional true/skip step.
    body.append("    do")
    for i, state in enumerate(test["loop"]):
        body.append(("    :: " if i == 0 else "       ") + step(state, f"loop[{i}]"))
    body.append("    od;")
    return Template(template).substitute(declarations=declarations,
                                         body="\n".join(body), formula=task["formula"])


def run_command(command: list[str], folder: Path, log: Path, timeout: float) -> subprocess.CompletedProcess:
    try:
        process = subprocess.run(command, cwd=folder, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                 errors="replace", timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        output = error.stdout or b""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        log.write_text(output + f"\nTIMEOUT after {timeout} seconds\n", encoding="utf-8")
        raise RuntimeError(f"Превышено время выполнения; см. {log}") from error
    except OSError as error:
        log.write_text(str(error) + "\n", encoding="utf-8")
        raise RuntimeError(f"Не удалось запустить {command[0]}; см. {log}") from error
    log.write_text(process.stdout, encoding="utf-8")
    return process


def checked_command(command: list[str], folder: Path, log: Path, timeout: float) -> subprocess.CompletedProcess:
    process = run_command(command, folder, log, timeout)
    if process.returncode != 0:
        raise RuntimeError(f"Команда {command[0]} завершилась с кодом {process.returncode}; см. {log}")
    return process


def check_environment(spin: str, cc: str, folder: Path, timeout: float) -> str:
    version = checked_command([spin, "-V"], folder, folder / "spin-version.log", timeout)
    probe = run_command([spin, "-f", "X probe"], folder, folder / "next-support.log", timeout)
    if probe.returncode or "never" not in probe.stdout:
        raise RuntimeError("SPIN не поддерживает X: нужна сборка SPIN с -DNXT")
    compiler = checked_command([cc, "--version"], folder, folder / "compiler-version.log", timeout)
    return version.stdout.strip() + "\n" + compiler.stdout.splitlines()[0]


def parse_result(output: str, returncode: int, trail_exists: bool) -> bool:
    """A resource limit or a broken tool must never count as an LTL violation."""
    if returncode != 0:
        raise RuntimeError(f"Верификатор завершился с кодом {returncode}")
    for pattern in (r"max search depth too small", r"out of memory", r"VECTORSZ.*too small",
                    r"reached -DMEMLIM", r"cannot allocate"):
        if re.search(pattern, output, re.IGNORECASE):
            raise RuntimeError("Проверка прервана ограничением ресурсов; см. verify.log")
    summary = re.search(r"\berrors:\s*(\d+)", output)
    if not summary:
        raise RuntimeError("В выводе верификатора нет итоговой статистики; см. verify.log")
    errors = int(summary.group(1))
    if errors == 0:
        if re.search(r"search not completed", output, re.IGNORECASE):
            raise RuntimeError("Поиск не завершён; выполнение свойства не подтверждено")
        return True
    violation = re.search(r"pan:\d+:\s*(acceptance cycle|assertion violated)", output)
    if not violation or not trail_exists:
        raise RuntimeError("Ошибка SPIN не подтверждена контрпримером LTL; см. verify.log")
    return False


def replay_trace(folder: Path, spin: str, timeout: float) -> str:
    snapshot = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    task, test = snapshot["task"], snapshot["test"]
    if not (folder / "model.pml.trail").is_file():
        raise RuntimeError(f"В {folder} нет контрпримера model.pml.trail")
    process = checked_command([spin, "-t", "-p", "-g", "model.pml"], folder,
                              folder / "replay.log", timeout)
    if "cannot find trail file" in process.stdout:
        raise RuntimeError("SPIN не смог прочитать контрпример; см. replay.log")
    lines = ["Контрпример:", f"t=0: {state_text(test['prefix'][0], task['predicates'])} (prefix[0])"]
    tick = 0
    for line in process.stdout.splitlines():
        if "START OF CYCLE" in line:
            lines.append("    --- начало цикла контрпримера ---")
        match = re.match(r"\s*TRACE ([^:]+): (.*)", line)
        if match:
            tick += 1
            lines.append(f"t={tick}: {match[2]} ({match[1]})")
    text = "\n".join(lines) + "\n"
    (folder / "counterexample.txt").write_text(text, encoding="utf-8")
    return text


def run_test(task: dict, test: dict, template: str, folder: Path,
             spin: str, cc: str, timeout: float = 30, depth: int = 10000) -> dict:
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "model.pml").write_text(generate_model(task, test, template), encoding="utf-8")
    snapshot = {"task": {key: value for key, value in task.items() if key != "tests"}, "test": test}
    (folder / "case.json").write_text(json.dumps(snapshot,
                                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result = {"id": f"{task['id']}/{test['name']}", "expected": test["expected"],
              "actual": None, "status": "ERROR", "note": test["note"], "detail": "", "trace": ""}
    try:
        checked_command([spin, "-o3", "-a", "model.pml"], folder, folder / "generate.log", timeout)
        checked_command([cc, "-O2", "-DNOREDUCE", "-o", "pan", "pan.c"],
                        folder, folder / "compile.log", timeout)
        process = run_command([str(folder / "pan"), "-a", "-b", f"-m{depth}", "-w18"],
                              folder, folder / "verify.log", timeout)
        actual = parse_result(process.stdout, process.returncode,
                              (folder / "model.pml.trail").is_file())
        result["actual"] = actual
        if not actual:
            result["trace"] = replay_trace(folder, spin, timeout)
        result["status"] = "PASS" if actual == test["expected"] else "FAIL"
        result["detail"] = "Свойство выполняется" if actual else "Найден контрпример"
    except (OSError, RuntimeError, ValueError) as error:
        result["detail"] = str(error)
    return result


def write_report(folder: Path, results: list[dict], environment: str, problem: str = "") -> str:
    counts = {status: sum(r["status"] == status for r in results) for status in ("PASS", "FAIL", "ERROR")}
    summary = f"Итого: {len(results)} тестов; " + "; ".join(f"{s}={n}" for s, n in counts.items())
    lines = ["ЛР1. Проверка формул LTL", datetime.now().astimezone().isoformat(timespec="seconds"),
             "", "Окружение:", environment, "", "PASS: результат совпал с ожиданием.",
             "FAIL: результат отличается от ожидания.", "ERROR: проверка не завершена корректно.", ""]
    for result in results:
        actual = "не определено" if result["actual"] is None else str(result["actual"])
        lines.extend([f"[{result['status']}] {result['id']}",
                      f"  Ожидание: {result['expected']}; результат SPIN: {actual}",
                      f"  Сценарий: {result['note']}", f"  {result['detail']}"])
        if result["trace"]:
            lines.append(result["trace"].rstrip())
        lines.append("")
    if problem:
        lines.extend([f"Ошибка запуска: {problem}", ""])
    lines.append(summary)
    (folder / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / "results.json").write_text(json.dumps({"environment": environment, "problem": problem,
                                                    "results": results, "counts": counts},
                                                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Проверка формул ЛР1 через SPIN")
    parser.add_argument("--tasks", type=Path, default=ROOT / "tasks", help="Каталог JSON-файлов")
    parser.add_argument("--test", default="*", help="Фильтр вида '1.1/*' или '*/never'")
    parser.add_argument("--spin", default="spin", help="Команда SPIN или путь к ней")
    parser.add_argument("--cc", default="cc", help="Компилятор C: cc, clang или gcc")
    parser.add_argument("--timeout", type=float, default=30, help="Секунд на одну внешнюю команду")
    parser.add_argument("--depth", type=int, default=10000, help="Максимальная глубина поиска")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true", help="Проверить окружение")
    action.add_argument("--list", action="store_true", help="Показать доступные тесты")
    action.add_argument("--replay", type=Path, help="Воспроизвести контрпример из папки теста")
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.depth <= 0:
        parser.error("--timeout и --depth должны быть положительными конечными числами")
    try:
        if args.list:
            tasks = load_tasks(args.tasks)
            for task in tasks:
                for test in task["tests"]:
                    name = f"{task['id']}/{test['name']}"
                    if fnmatch.fnmatchcase(name, args.test):
                        print(f"{name}: expected={test['expected']}; {test['note']}")
            return 0
        spin = shutil.which(args.spin)
        require(spin is not None, f"SPIN не найден: {args.spin}")
        if args.replay:
            print(replay_trace(args.replay.resolve(), spin, args.timeout), end="")
            return 0
        cc = shutil.which(args.cc)
        require(cc is not None, f"Компилятор C не найден: {args.cc}")
        build = ROOT / "build"
        build.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d_%H%M%S_"), dir=build))
        results, environment, problem = [], "", ""
        try:
            environment = check_environment(spin, cc, folder, args.timeout)
            print(environment, flush=True)
            if not args.check:
                tasks = load_tasks(args.tasks)
                selected = [(task, test) for task in tasks for test in task["tests"]
                            if fnmatch.fnmatchcase(f"{task['id']}/{test['name']}", args.test)]
                require(bool(selected), f"Нет тестов по фильтру {args.test!r}")
                template = (ROOT / "model.pml.template").read_text(encoding="utf-8")
                for task, test in selected:
                    result = run_test(task, test, template, folder / task["id"] / test["name"],
                                      spin, cc, args.timeout, args.depth)
                    results.append(result)
                    print(f"[{result['status']}] {result['id']}: {result['detail']}", flush=True)
        except (OSError, RuntimeError, ValueError) as error:
            problem = str(error)
            print(f"ERROR: {problem}", file=sys.stderr)
        summary = write_report(folder, results, environment, problem)
        print("Окружение готово." if args.check and not problem else summary)
        print(f"Отчёт: {folder / 'report.txt'}")
        if problem or any(r["status"] == "ERROR" for r in results):
            return 2
        return 1 if any(r["status"] == "FAIL" for r in results) else 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
