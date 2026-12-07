from django.db import migrations


EXAMPLES = (
    (
        "after-school-keys.musicxml", "放学后的四小节", "keys", "beginner",
        "C 大调 · 84 BPM。键盘右手旋律，先用节拍器慢练。",
        ("C4 E4 G4 E4", "D4 F4 A4 F4", "E4 G4 A4 G4", "F4 E4 D4 C4"),
    ),
    (
        "violet-guitar.musicxml", "紫光 Riff", "guitar", "intermediate",
        "A 小调 · 108 BPM。四小节电吉他循环，最后两拍留意换弦。",
        ("A3 C4 E4 G4", "A4 G4 E4 C4", "A3 B3 C4 E4", "G4 E4 C4 A3"),
    ),
    (
        "night-bus-bass.musicxml", "末班车 Bassline", "bass", "beginner",
        "C 大调 · 96 BPM。贝斯练习，四分音符保持时值均匀。",
        ("C2 C2 G2 A2", "A2 E2 G2 A2", "F2 C3 A2 G2", "G2 D3 B2 G2"),
    ),
)


def add_examples(apps, schema_editor):
    score = apps.get_model("bands", "Score")
    for filename, title, instrument, difficulty, description, measures in EXAMPLES:
        is_bass = instrument == "bass"
        clef = "<sign>F</sign><line>4</line>" if is_bass else "<sign>G</sign><line>2</line>"
        tempo = {"keys": 84, "guitar": 108, "bass": 96}[instrument]
        xml_measures = []
        for number, measure in enumerate(measures, start=1):
            attributes = ""
            if number == 1:
                attributes = (
                    "<attributes><divisions>1</divisions><key><fifths>0</fifths></key>"
                    "<time><beats>4</beats><beat-type>4</beat-type></time>"
                    f"<clef>{clef}</clef></attributes>"
                    "<direction><direction-type><metronome><beat-unit>quarter</beat-unit>"
                    f"<per-minute>{tempo}</per-minute></metronome></direction-type>"
                    f'<sound tempo="{tempo}"/></direction>'
                )
            notes = "".join(
                f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch>"
                "<duration>1</duration><type>quarter</type></note>"
                for step, octave in measure.split()
            )
            xml_measures.append(f'<measure number="{number}">{attributes}{notes}</measure>')
        musicxml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<score-partwise version="4.0">'
            f"<work><work-title>{title}</work-title></work>"
            '<part-list><score-part id="P1">'
            f"<part-name>{instrument.title()}</part-name></score-part></part-list>"
            f'<part id="P1">{"".join(xml_measures)}</part></score-partwise>'
        )
        score.objects.using(schema_editor.connection.alias).create(
            title=title,
            instrument=instrument,
            difficulty=difficulty,
            description=description,
            is_example=True,
            filename=filename,
            content=musicxml.encode("utf-8"),
        )


def remove_examples(apps, schema_editor):
    apps.get_model("bands", "Score").objects.using(schema_editor.connection.alias).filter(
        is_example=True,
        filename__in=[entry[0] for entry in EXAMPLES],
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("bands", "0001_initial")]
    operations = [migrations.RunPython(add_examples, remove_examples)]
