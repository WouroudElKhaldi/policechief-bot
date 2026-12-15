from bot.kb import KnowledgeBase, tokens


def _kb(tmp_path):
    (tmp_path / "guides").mkdir()
    (tmp_path / "guides" / "vault.md").write_text(
        "# Vault Trap\nkeywords: heist, rally\nsource: x\n\n## Tranquilizers\nDonate 1200 for +25%.\n\n"
        "## Lineups\nBrooke Scarlett Lucy captain.\n", encoding="utf-8")
    (tmp_path / "guides" / "k9.md").write_text(
        "# K9 Pet System\nkeywords: dog, buggy\n\n## Frisbee\nTwice per dog per day.\n", encoding="utf-8")
    return KnowledgeBase(tmp_path)


def test_tokens_fold_plurals_and_stopwords():
    assert tokens("The Heroes and troops") == ["heroe", "troop"]


def test_search_picks_matching_section(tmp_path):
    kb = _kb(tmp_path)
    hits = kb.search("how many tranquilizers to donate")
    assert hits and hits[0][1].heading == "Tranquilizers"
    assert kb.search("dog frisbee")[0][1].doc == "K9 Pet System"
    assert kb.titles() == ["K9 Pet System", "Vault Trap"]


def test_context_respects_budget_and_handles_no_match(tmp_path):
    kb = _kb(tmp_path)
    assert len(kb.context("vault rally heist", budget_chars=60)) <= 60
    assert kb.context("zzzz qqqq") == ""


def test_real_library_loads():
    kb = KnowledgeBase()
    assert kb.titles(), "knowledge/kb should hold the scraped pages"
    for _, c in kb.search("vault tranquilizer"):
        assert c.text


def test_system_prompt_keeps_hard_rules_and_adds_library(settings, monkeypatch):
    from bot.brain import DeepSeekBrain
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    brain = DeepSeekBrain(settings, [{"name": "gather", "params": {}, "purpose": "x"}])
    state = {"screen": "mafia attack event", "recent_alliance_chat": ["mafia waves at 21:00 recall marches"]}
    prompt = brain._system(100, "T7 troops", brain._query(state, []))
    assert "# HARD RULES" in prompt and "Never buy anything with real money" in prompt
    assert "# HOW TO DECIDE" in prompt and "# REFERENCE LIBRARY" in prompt
    assert "Mafia Attack" in prompt.split("# REFERENCE LIBRARY", 1)[1]


def test_long_tables_split_by_level_range(tmp_path):
    rows = "\n".join(f"Lv{i}: cash {i * 1000} | needs Police Cell Lv{i - 1}" for i in range(2, 120))
    (tmp_path / "b.md").write_text(f"# Buildings\n\n## Gas Station upgrade costs\n{rows}\n", encoding="utf-8")
    kb = KnowledgeBase(tmp_path)
    heads = [c.heading for c in kb.chunks]
    assert len(heads) > 1 and heads[0].startswith("Gas Station upgrade costs (Lv2-")
    assert all(len(c.text) <= 1500 for c in kb.chunks)
    assert "Lv100:" in kb.search("gas station level 100")[0][1].text
