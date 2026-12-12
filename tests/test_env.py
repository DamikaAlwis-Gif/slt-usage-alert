from slt_alert.main import REQUIRED_VARS, load_env, main, require

SECRET = "s3cret-value-should-never-print"


def full_env(**overrides):
    env = {name: f"{SECRET}-{name}" for name in REQUIRED_VARS}
    env.update(overrides)
    return env


def write(tmp_path, text):
    path = tmp_path / ".env"
    path.write_text(text)
    return path


# --- load_env -------------------------------------------------------------

def test_parses_key_value_skips_blanks_and_comments(tmp_path):
    path = write(tmp_path, "# comment\n\nA=1\n  B = two  \n   # indented comment\n")
    assert load_env(path) == {"A": "1", "B": "two"}


def test_strips_matching_quotes_only(tmp_path):
    path = write(tmp_path, "A=\"x y\"\nB='z'\nC=\"unmatched'\nD=a=b\n")
    assert load_env(path) == {"A": "x y", "B": "z", "C": "\"unmatched'", "D": "a=b"}


def test_ignores_lines_without_equals(tmp_path):
    path = write(tmp_path, "garbage\nA=1\n")
    assert load_env(path) == {"A": "1"}


def test_missing_file_is_empty(tmp_path):
    assert load_env(tmp_path / "nope.env") == {}


# --- require --------------------------------------------------------------

def test_require_reports_every_missing_or_empty_name_in_order():
    env = {"A": "1", "C": "", "D": "   "}
    assert require(["A", "B", "C", "D"], env) == ["B", "C", "D"]


def test_require_all_present():
    assert require(["A"], {"A": "1"}) == []


# --- main -----------------------------------------------------------------

def test_main_all_missing_exits_1_and_lists_all(tmp_path, capsys):
    code = main(env_path=tmp_path / ".env", environ={})
    out = capsys.readouterr()
    assert code == 1
    assert out.err.strip() == "Missing required environment variables: " + ", ".join(REQUIRED_VARS)


def passes_env_check(tmp_path, env_path, environ, capsys):
    """Run main up to the step after the env check: a missing config stops it before any read."""
    code = main(env_path=env_path, environ=environ, config_path=tmp_path / "no-config.yaml",
                state_path=tmp_path / "state.json")
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err
    return code == 1 and out.err.startswith("Config error: ")


def test_main_reads_dotenv_and_passes_env_check(tmp_path, capsys):
    path = write(tmp_path, "".join(f"{k}={v}\n" for k, v in full_env().items()))
    assert passes_env_check(tmp_path, path, {}, capsys)


def test_main_one_empty_var_names_only_that_var(tmp_path, capsys):
    path = write(tmp_path, "".join(f"{k}={v}\n" for k, v in full_env(TELEGRAM_CHAT_ID="").items()))
    code = main(env_path=path, environ={})
    out = capsys.readouterr()
    assert code == 1
    assert out.err.strip() == "Missing required environment variables: TELEGRAM_CHAT_ID"
    assert SECRET not in out.out + out.err


def test_real_environment_overrides_dotenv(tmp_path, capsys):
    # .env lacks SLT_PASSWORD and has an empty SLT_USERNAME; the real environment supplies both.
    file_env = full_env(SLT_USERNAME="")
    del file_env["SLT_PASSWORD"]
    path = write(tmp_path, "".join(f"{k}={v}\n" for k, v in file_env.items()))
    assert passes_env_check(tmp_path, path, {"SLT_USERNAME": "u", "SLT_PASSWORD": "p"}, capsys)


def test_empty_real_variable_overrides_dotenv_value(tmp_path, capsys):
    # GitHub Actions passes an unset secret as an empty string; that must count as missing.
    path = write(tmp_path, "".join(f"{k}={v}\n" for k, v in full_env().items()))
    code = main(env_path=path, environ={"SLT_CLIENT_ID": ""})
    assert code == 1
    assert "SLT_CLIENT_ID" in capsys.readouterr().err
