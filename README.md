# Env Contract Check

A small Python CLI for comparing a project's dotenv template with its local
settings. It helps catch missing or unexpected environment keys before starting
an app. Offline, no dependencies, no file writes, no execution or expansion
of values. Default reports counts only; neither mode prints values.

Requires Python 3.10+.

## Usage

```sh
python3 env_contract_check.py .env.example .env
python3 env_contract_check.py .env.example .env --require-nonempty --ignore-extra
```

Use `python` or `py -3` on Windows. With a synthetic template containing
two keys and an actual file containing only one nonempty matching key, output is:

```text
template=2 actual=1 missing=1 extra=0 empty=0
FAIL
```

| Option | Effect |
|---|---|
| `--ignore-extra` | Report additional local keys but do not fail on them. |
| `--require-nonempty` | Fail when a matching key has a literally empty value. |
| `--show-keys` | Print names of differing keys; review before sharing. |

Exit codes: **0** contract passes; **1** contract drift; **2** invalid input or usage.

## Supported input & limitations

- UTF-8 files (BOM accepted), single-line assignments with ASCII identifiers,
  comments, optional `export`, spaces around assignment, and single/double quotes.
  Duplicate assignments are errors, not silently resolved.
- Every template key is expected; template values have no effect on validation.
  Empty means literal empty, not runtime resolution. Unresolved references,
  placeholders, whitespace inside quotes, and arbitrary nonempty values may pass.
- Unquoted inline comments must follow horizontal whitespace; a hash directly
  after `=` is treated literally. Single quotes are literal, double quotes
  support escaped quote delimiters. Multiline values, shell syntax, dialect-specific
  escape semantics, expansions, and type validation are outside the scope.
  This is a contract checker, not a full dotenv parser or a security scanner.
- Input paths are local, read-only. Parse errors include the input role and line
  number without the raw text. Optional key names may themselves reveal details;
  don't use `--show-keys` in shared logs unless reviewed. Never expose real
  dotenv files in public bug reports.

## Test

```sh
python3 -m unittest discover -s tests -v
```

Tests generate synthetic temporary files. The CI workflow is supplied for
cross-platform checks; Python 3.10+ compatibility is targeted.

---

## 中文说明

一个离线的 dotenv 配置契约检查工具，用于比较模板文件与本地配置文件的键名，发现
缺少、多余或空值的配置项。仅使用 Python 3.10+ 标准库，不联网、不修改文件、不执行
配置内容；默认只输出数量，任何模式都不会输出值。

```sh
python3 env_contract_check.py .env.example .env
```

- `--ignore-extra`：允许额外键；`--require-nonempty`：要求模板所列的本地键不为空。
- `--show-keys`：额外显示存在差异的键名；键名也可能有敏感信息，分享前请检查。
- 返回码 0 表示通过，1 表示差异，2 表示输入或参数错误。
- 支持 UTF-8、单行赋值、注释、单双引号及可选 export；重复键报错。
- 不支持完整 Bash/dotenv 语法和多行值，不展开变量，也不校验类型或真实能否连接服务。
  空值检查仅针对字面值，不代表凭证有效。

测试：`python3 -m unittest discover -s tests -v`。

MIT License.
