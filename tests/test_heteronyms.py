"""Heteronyms: the words said two ways get respelled for Piper only where the meaning is clear."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import heteronyms  # noqa: E402
import local_skills  # noqa: E402
import tts_piper  # noqa: E402

fix = heteronyms.fix


def check(pairs):
    for raw, want in pairs:
        got = fix(raw)
        assert got == want, (raw, got, want)


def test_her_own_lines():
    check([
        ("It's wind-down time, and you know what that means.", "It's wined-down time, and you know what that means."),
        ("Hey Chatty, wind down.", "Hey Chatty, wined down."),
        ("Rain is coming. Close the windows!", "Rain is coming. Cloze the windows!"),
        ("Mostly you. Okay, electricity is a close second.", "Mostly you. Okay, electricity is a close second."),
        ("Greenhouse? Present!", "Greenhouse? Present!"),
        ("I can't read the news yet, but I can tell you the weather.",
         "I can't read the news yet, but I can tell you the weather."),
        ("I'll read it later this morning.", "I'll read it later this morning."),
    ])


def test_wind_and_wound():
    check([
        ("Wind the clock.", "Wined the clock."),
        ("Don't forget to wind it up.", "Don't forget to wined it up."),
        ("The wind is strong.", "The wind is strong."),
        ("Strong wind tonight, gusts to 40.", "Strong wind tonight, gusts to 40."),
        ("The wind down here is chilly.", "The wind down here is chilly."),
        ("I wound up in the garden.", "I wownd up in the garden."),
        ("The wound healed.", "The wound healed."),
    ])


def test_close():
    check([
        ("Close the door.", "Cloze the door."),
        ("Please close it.", "Please cloze it."),
        ("Close your eyes and rest.", "Cloze your eyes and rest."),
        ("The storm is close.", "The storm is close."),
        ("It's close to home.", "It's close to home."),
        ("That was a close call.", "That was a close call."),
        ("So close the whole time.", "So close the whole time."),
    ])


def test_read_past_and_present():
    check([
        ("I read it yesterday.", "I red it yesterday."),
        ("She read the note.", "She red the note."),
        ("It was read aloud.", "It was red aloud."),
        ("I read the forecast yesterday, and I'll read it again tomorrow.",
         "I red the forecast yesterday, and I'll read it again tomorrow."),
        ("I read books.", "I read books."),
        ("Read me the news.", "Read me the news."),
        ("Will she read it?", "Will she read it?"),
        ("Did you read it last night?", "Did you read it last night?"),
        ("Make it read better.", "Make it read better."),
        ("I want to read it again yesterday's way.", "I want to read it again yesterday's way."),
    ])


def test_lead_excuse_content_tear():
    check([
        ("The old pipes were made of lead.", "The old pipes were made of led."),
        ("Is there lead in the water?", "Is there led in the water?"),
        ("Lead paint is dangerous.", "Led paint is dangerous."),
        ("Lead the way!", "Lead the way!"),
        ("Rain takes the lead today.", "Rain takes the lead today."),
        ("Excuse me!", "Excuze me!"),
        ("That's no excuse.", "That's no excuse."),
        ("Tiny looks content.", "Tiny looks contentt."),
        ("I'm content with that.", "I'm contentt with that."),
        ("The content is good.", "The content is good."),
        ("Content creators are busy.", "Content creators are busy."),
        ("Tear it apart.", "Tair it apart."),
        ("Normal wear and tear.", "Normal wear and tair."),
        ("A tear rolled down.", "A tear rolled down."),
    ])


def test_the_rest():
    check([
        ("She dove into the pool.", "She doave into the pool."),
        ("A dove in the tree.", "A dove in the tree."),
        ("I caught a bass.", "I caught a bas."),
        ("Turn up the bass.", "Turn up the bass."),
        ("Take a bow!", "Take a bough!"),
        ("A bow and arrow.", "A bow and arrow."),
        ("A minute detail.", "A my-newt detail."),
        ("In a minute.", "In a minute."),
        ("Separate the eggs.", "Separayt the eggs."),
        ("A separate room.", "A separate room."),
        ("Estimate the cost.", "Estimayt the cost."),
        ("A rough estimate.", "A rough estimate."),
    ])


def test_capitals_kept():
    assert fix("CLOSE THE DOOR") == "CLOZE THE DOOR"
    assert fix("Close the door") == "Cloze the door"


def test_left_alone_when_off_or_empty():
    assert fix("") == ""
    heteronyms.ON = False
    try:
        assert fix("Close the door.") == "Close the door."
    finally:
        heteronyms.ON = True


def test_piper_gets_the_respelling():
    assert tts_piper.for_speech("Mm-hmm. Close the windows!") == f"{tts_piper.MM_HMM}. Cloze the windows!"


def test_the_easter_egg():
    reply = local_skills.handle("what's a heteronym")
    assert reply == heteronyms.DEMO
    assert local_skills.handle("say some heteronyms") == heteronyms.DEMO
    spoken = fix(heteronyms.DEMO)
    assert "cloze the windows, the storm is close" in spoken
    assert "I red the forecast yesterday, and I'll read it again" in spoken
    assert "looks contentt" in spoken and "best content" in spoken
    assert heteronyms.handle("what time is it") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
