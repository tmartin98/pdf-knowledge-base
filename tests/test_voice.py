from app.voice import find_names

TEXTS = [
    (
        "To Sherlock Holmes she is always the woman. I have seldom heard him mention her. "
        "Then Sherlock Holmes looked at Irene Adler. The letter came from Prague, said Watson."
    ),
    (
        "“You could not have come at a better time,” said Watson. Irene Adler smiled at Watson. "
        "Holmes was in Prague. You know you can trust me, Mr Holmes, and I’m sure Mr Watson. So I’m off."
    ),
    "Akkor Szalai Bálint gyújtotta meg a lámpát. Eszter segített, és Szalai Bálint örült.",
]


def test_finds_repeated_names_but_not_sentence_starts_or_common_words():
    names = find_names(TEXTS)

    assert {"Sherlock Holmes", "Watson", "Prague", "Szalai Bálint"} <= set(names)
    # Sentence-initial words ("Then", "Akkor") and capitalised common words ("You") are not names.
    assert not {"Then", "Akkor", "You", "I", "Mr", "I’m"} & set(names)
    # Seen only once mid-sentence, so not trusted as a name.
    assert "Eszter" not in names


def test_limit_keeps_the_most_frequent():
    assert find_names(TEXTS, limit=1) == ["Watson"]
