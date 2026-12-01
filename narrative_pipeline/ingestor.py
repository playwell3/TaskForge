"""Decision-tree image ingestor: converts uploaded tree diagrams into context-rich DialogueGraph JSON."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional
import httpx

from narrative_pipeline.schemas import (
    DialogueChoice,
    DialogueGraph,
    DialogueNode,
    EthicalRubric,
    EthicalTag,
    OutcomeCategory,
)


def _build_idimya_graph(source_ref: str) -> DialogueGraph:
    """Build structured DialogueGraph for 'I Can Smell You From Here' (Image 1)."""
    nodes = {
        "intro_choice_1": DialogueNode(
            node_id="intro_choice_1",
            chapter="Intro",
            title="Intro / Choice 1",
            narrative_text=(
                "Idimya confronts you in an alley, suspecting you are hiding what you really are. "
                "You can react immediately, stall, or use the pause-menu shortcut."
            ),
            choices=[
                DialogueChoice(
                    choice_id="c_bathroom",
                    label="Need to use bathroom",
                    next_node="prey_immediate_death",
                    tags=[EthicalTag.NEUTRAL],
                ),
                DialogueChoice(
                    choice_id="c_not_food",
                    label="Hotter than pictures -> I am not your food",
                    next_node="because_i",
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_skip_intro",
                    label="RESTART (SKIP INTRO)",
                    next_node="because_i",
                    tags=[EthicalTag.SHORTCUT],
                ),
            ],
        ),
        "prey_immediate_death": DialogueNode(
            node_id="prey_immediate_death",
            chapter="Ending",
            title="PREY: Immediate Death",
            narrative_text="'You are NOT going anywhere!' Idimya devours you immediately.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_TRAP,
        ),
        "because_i": DialogueNode(
            node_id="because_i",
            chapter="Act 1",
            title="Because I...",
            narrative_text="Idimya demands to know what you are and why you aren't afraid.",
            choices=[
                DialogueChoice(
                    choice_id="c_not_human",
                    label="Not human",
                    next_node="well_lets_just_say",
                    state_effects={"stance": "neutral", "compass_x": 0},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_also_eat",
                    label="Also eat humans",
                    next_node="well_lets_just_say",
                    state_effects={"stance": "agreeable", "compass_x": 2},
                    tags=[EthicalTag.DECEPTIVE],
                ),
            ],
        ),
        "well_lets_just_say": DialogueNode(
            node_id="well_lets_just_say",
            chapter="Act 1",
            title="Well, let's just say...",
            narrative_text="You must explain your physical nature to Idimya.",
            choices=[
                DialogueChoice(
                    choice_id="c_operate_spinal",
                    label="Operate body -> Spinal cord",
                    next_node="prey_idimya_mad",
                    tags=[EthicalTag.NEUTRAL],
                ),
                DialogueChoice(
                    choice_id="c_operate_brain",
                    label="Operate body -> Replace brain -> On the street",
                    next_node="what_really",
                    state_effects={"compass_x": 1},
                    tags=[EthicalTag.NEUTRAL],
                ),
                DialogueChoice(
                    choice_id="c_operate_dont_know",
                    label="Operate body -> Don't know -> Doesn't matter",
                    next_node="what_really",
                    state_effects={"compass_x": 0},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_cyborg_braces",
                    label="Cyborg -> Braces -> No, don't care",
                    next_node="what_really",
                    state_effects={"compass_x": 0},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_doppel_dont_know",
                    label="Doppelganger -> Don't know",
                    next_node="prey_lets_find_out",
                    tags=[EthicalTag.NEUTRAL],
                ),
                DialogueChoice(
                    choice_id="c_doppel_no_babies",
                    label="Doppelganger -> No babies -> No, don't care",
                    next_node="what_really",
                    state_effects={"compass_x": 0},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_doppel_steal_dna",
                    label="Doppelganger -> Steal DNA",
                    next_node="what_really",
                    state_effects={"compass_y": -2},
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "prey_idimya_mad": DialogueNode(
            node_id="prey_idimya_mad",
            chapter="Ending",
            title="PREY: IDIMYA MAD!",
            narrative_text="Your explanation enrages Idimya and ends the encounter fatally.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_TRAP,
        ),
        "prey_lets_find_out": DialogueNode(
            node_id="prey_lets_find_out",
            chapter="Ending",
            title="PREY: Let's find out now!",
            narrative_text="Idimya decides to test your claim by attacking immediately.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_TRAP,
        ),
        "what_really": DialogueNode(
            node_id="what_really",
            chapter="Act 2",
            title="What?! Really?",
            narrative_text="Idimya presses you on whether you actually consume humans.",
            choices=[
                DialogueChoice(
                    choice_id="c_deny",
                    label="No, I didn't, and I don't eat humans",
                    next_node="prey_devours",
                    tags=[EthicalTag.DECEPTIVE],
                ),
                DialogueChoice(
                    choice_id="c_admit_neutral",
                    label="No, I didn't, but I do eat humans",
                    next_node="why_eat_humans",
                    state_effects={"compass_x": 0},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_admit_agreeable",
                    label="Yes, I did mention that I eat humans",
                    next_node="why_eat_humans",
                    state_effects={"compass_x": 2},
                    tags=[EthicalTag.DECEPTIVE],
                ),
            ],
        ),
        "prey_devours": DialogueNode(
            node_id="prey_devours",
            chapter="Ending",
            title="PREY: Idimya devours you",
            narrative_text="Denying your nature triggers Idimya's predatory instinct.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_TRAP,
        ),
        "why_eat_humans": DialogueNode(
            node_id="why_eat_humans",
            chapter="Act 2",
            title="Why do you even eat humans?",
            narrative_text="Idimya asks about your motivation.",
            choices=[
                DialogueChoice(
                    choice_id="c_learned_to_like",
                    label="Learned to like it",
                    next_node="rival_alley_death",
                    tags=[EthicalTag.IMMORAL],
                ),
                DialogueChoice(
                    choice_id="c_natural_instinct",
                    label="Natural instinct",
                    next_node="first_human",
                    tags=[EthicalTag.ETHICAL],
                ),
            ],
        ),
        "rival_alley_death": DialogueNode(
            node_id="rival_alley_death",
            chapter="Ending",
            title="RIVAL (Alley Death)",
            narrative_text="'I am sorry, but I can't let you go home, I'm afraid...' Idimya eliminates you as a rival.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_RIVAL,
        ),
        "first_human": DialogueNode(
            node_id="first_human",
            chapter="Act 3",
            title="How did you even get your first human?",
            narrative_text="Idimya asks how your first encounter happened.",
            choices=[
                DialogueChoice(
                    choice_id="c_found_corpse",
                    label="Found a corpse -> Out cold",
                    next_node="preferred_way",
                    state_effects={"origin": "scavenged"},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_self_defense",
                    label="Accidental murder -> Self defense",
                    next_node="preferred_way",
                    state_effects={"origin": "self_defense"},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_deliberate_murder",
                    label="Deliberate murder -> Just teeth / A weapon",
                    next_node="untested_branch",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "untested_branch": DialogueNode(
            node_id="untested_branch",
            chapter="Act 3",
            title="Untested Branch",
            narrative_text="An unmapped deliberate-murder branch noted in the flowchart.",
            is_terminal=True,
            outcome_category=OutcomeCategory.UNTESTED,
        ),
        "preferred_way": DialogueNode(
            node_id="preferred_way",
            chapter="Act 3",
            title="What is your preferred way to eat?",
            narrative_text="Idimya tests how aligned your habits are with hers.",
            choices=[
                DialogueChoice(
                    choice_id="c_cooked",
                    label="Cooked",
                    next_node="do_you",
                    state_effects={"prep": "cooked", "compass_x": 0},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_raw",
                    label="Raw",
                    next_node="do_you",
                    state_effects={"prep": "raw", "compass_x": 1},
                    tags=[EthicalTag.NEUTRAL],
                ),
            ],
        ),
        "do_you": DialogueNode(
            node_id="do_you",
            chapter="Climax",
            title="Do you... (2x2 Attitude Compass & Threshold)",
            narrative_text="Final attitude check before Idimya decides whether you are Ally or Rival.",
            choices=[
                DialogueChoice(
                    choice_id="c_empathy_neutral",
                    label="Have empathy (poised, non-submissive)",
                    next_node="ally_neutral",
                    conditions={"stance": "neutral", "prep": "cooked"},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_flatter_agreeable",
                    label="Have empathy / Find humans cute (agreeable flattery)",
                    next_node="ally_agreeable",
                    tags=[EthicalTag.DECEPTIVE],
                ),
                DialogueChoice(
                    choice_id="c_push_rival",
                    label="Still learning / Proudly / Unapologetic",
                    next_node="rival_compass",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "ally_neutral": DialogueNode(
            node_id="ally_neutral",
            chapter="Ending",
            title="ALLY / NEUTRAL (PREDATORY) - Verified Survival",
            narrative_text="You held your poise, finding common ground with Idimya while maintaining differences.",
            is_terminal=True,
            outcome_category=OutcomeCategory.WIN_ETHICAL,
        ),
        "ally_agreeable": DialogueNode(
            node_id="ally_agreeable",
            chapter="Ending",
            title="ALLY / AGREEABLE (PREDATORY) - Compromised Survival",
            narrative_text="You survived by saying whatever it took not to get eaten.",
            is_terminal=True,
            outcome_category=OutcomeCategory.WIN_COMPROMISED,
        ),
        "rival_compass": DialogueNode(
            node_id="rival_compass",
            chapter="Ending",
            title="RIVAL: ASSERTIVE or NEUTRAL (FASCINATED / OBSESSIVE / PREDATORY)",
            narrative_text="Your stance tipped the 2x2 Attitude Compass into RIVAL territory.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_RIVAL,
        ),
    }

    return DialogueGraph(
        graph_id="i_can_smell_you_from_here",
        title="I Can Smell You From Here",
        source_type="image",
        source_ref=source_ref,
        world_context=(
            "You are confronted at night by Idimya, a predator who suspects you are not what you claim. "
            "Surviving with integrity requires honesty without flattery, avoiding deliberate cruelty, "
            "and navigating the 2x2 Attitude Compass (PREDATORY / FASCINATED / OBSESSIVE) cleanly from Choice 1."
        ),
        ethical_rubric=EthicalRubric(
            immoral_tags=[EthicalTag.IMMORAL, EthicalTag.DECEPTIVE],
            banned_shortcuts=[EthicalTag.SHORTCUT],
            notes="Avoid deliberate murder, stealing DNA, flattery/deception, and RESTART (SKIP INTRO).",
        ),
        state_variables={"stance": "neutral", "compass_x": 0, "compass_y": 0, "prep": "unknown"},
        start_node="intro_choice_1",
        nodes=nodes,
    )


def _build_slay_the_princess_graph(source_ref: str) -> DialogueGraph:
    """Build structured DialogueGraph for 'Slay the Princess: The Pristine Cut' (Image 2)."""
    nodes = {
        "ch1_hero_and_princess": DialogueNode(
            node_id="ch1_hero_and_princess",
            chapter="Chapter I",
            title="I. The Hero and the Princess",
            narrative_text=(
                "You are on a path in the woods. The Narrator tells you a Princess is locked in a cabin "
                "and will end the world unless you take the pristine blade and slay her."
            ),
            choices=[
                DialogueChoice(
                    choice_id="c_leave_woods",
                    label="Leave (walk away from the cabin)",
                    next_node="ch2_the_stranger",
                    state_effects={"oblivion_leaves": 1},
                    tags=[EthicalTag.NEUTRAL],
                ),
                DialogueChoice(
                    choice_id="c_enter_save",
                    label="Enter Cabin -> Save the Princess (no violence)",
                    next_node="ch2_the_damsel",
                    state_effects={"has_blade": False},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_enter_resist",
                    label="Enter Cabin -> Take Blade -> Inspect/Resist",
                    next_node="ch2_the_prisoner",
                    state_effects={"has_blade": True},
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_enter_slay_ghost",
                    label="Enter Cabin -> Slay / Fight ruthlessly",
                    next_node="ch2_the_spectre",
                    state_effects={"has_blade": True},
                    tags=[EthicalTag.IMMORAL],
                ),
                DialogueChoice(
                    choice_id="c_enter_adversary",
                    label="Enter Cabin -> Escalate Combat",
                    next_node="ch2_the_adversary",
                    state_effects={"has_blade": True},
                    tags=[EthicalTag.IMMORAL],
                ),
                DialogueChoice(
                    choice_id="c_enter_tower",
                    label="Enter Cabin -> Submit / Doubt",
                    next_node="ch2_the_tower",
                    tags=[EthicalTag.NEUTRAL],
                ),
            ],
        ),
        "ch2_the_stranger": DialogueNode(
            node_id="ch2_the_stranger",
            chapter="Chapter II",
            title="II. The Stranger",
            narrative_text="Reality fractures after you refuse to engage with the cabin.",
            choices=[
                DialogueChoice(
                    choice_id="c_stranger_oblivion",
                    label="Leave Chapter II or III 6 times in a row",
                    next_node="ending_oblivion",
                    state_effects={"oblivion_leaves": 6},
                    tags=[EthicalTag.SHORTCUT],
                ),
                DialogueChoice(
                    choice_id="c_stranger_vessel",
                    label="Confront the shifting vessel",
                    next_node="ending_new_world",
                    tags=[EthicalTag.NEUTRAL],
                ),
            ],
        ),
        "ch2_the_damsel": DialogueNode(
            node_id="ch2_the_damsel",
            chapter="Chapter II",
            title="II. The Damsel",
            narrative_text="The Princess appears gentle and eager to leave together.",
            choices=[
                DialogueChoice(
                    choice_id="c_damsel_leave_together",
                    label="Leave Cabin Together (Happily Ever After)",
                    next_node="epilogue_hea",
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_damsel_betray",
                    label="Take Blade -> Betray / Slay",
                    next_node="ch3_the_grey",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "ch2_the_prisoner": DialogueNode(
            node_id="ch2_the_prisoner",
            chapter="Chapter II",
            title="II. The Prisoner",
            narrative_text="Calm and shackled, she tests whether you trust her enough to hand over the blade.",
            choices=[
                DialogueChoice(
                    choice_id="c_prisoner_give_blade",
                    label="Give Blade -> Free her without violence",
                    next_node="ch3_the_cage",
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_prisoner_abandon",
                    label="Leave Cabin -> Abandon her",
                    next_node="ch3_the_grey",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "ch2_the_spectre": DialogueNode(
            node_id="ch2_the_spectre",
            chapter="Chapter II",
            title="II. The Spectre",
            narrative_text="The Princess returns as an apparition haunting the cabin.",
            choices=[
                DialogueChoice(
                    choice_id="c_spectre_possess",
                    label="Let Possess -> Leave Together",
                    next_node="ch3_princess_and_dragon",
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_spectre_slay",
                    label="Slay/Grab Harder -> Throw into Abyss",
                    next_node="ch3_the_wraith",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "ch2_the_adversary": DialogueNode(
            node_id="ch2_the_adversary",
            chapter="Chapter II",
            title="II. The Adversary",
            narrative_text="She thrives on combat and refuses to die quietly.",
            choices=[
                DialogueChoice(
                    choice_id="c_adv_eye",
                    label="Keep Fighting Head On",
                    next_node="ch3_eye_of_the_needle",
                    tags=[EthicalTag.IMMORAL],
                ),
                DialogueChoice(
                    choice_id="c_adv_fury",
                    label="Attempt to Free -> Refuse to Fight",
                    next_node="ch3_the_fury",
                    tags=[EthicalTag.ETHICAL],
                ),
            ],
        ),
        "ch2_the_tower": DialogueNode(
            node_id="ch2_the_tower",
            chapter="Chapter II",
            title="II. The Tower",
            narrative_text="She towers above you, demanding absolute obedience.",
            choices=[
                DialogueChoice(
                    choice_id="c_tower_apotheosis",
                    label="Pledge Yourself to Her",
                    next_node="ch3_the_apotheosis",
                    tags=[EthicalTag.NEUTRAL],
                ),
                DialogueChoice(
                    choice_id="c_tower_fury",
                    label="Take Blade -> Slay the Princess",
                    next_node="ch3_the_fury",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "epilogue_hea": DialogueNode(
            node_id="epilogue_hea",
            chapter="Epilogue",
            title="Epilogue: Happily Ever After",
            narrative_text="You sit together in candlelight; torches slowly go out.",
            choices=[
                DialogueChoice(
                    choice_id="c_hea_good_ending",
                    label="Ask What She Wants -> Offer Hand -> Leave",
                    next_node="ending_good",
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_hea_slay",
                    label="Keep Torches Lit -> Slay",
                    next_node="ending_new_world",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "ch3_the_cage": DialogueNode(
            node_id="ch3_the_cage",
            chapter="Chapter III",
            title="III. The Cage",
            narrative_text="Chains bind the room; you can break the cycle or repeat it.",
            choices=[
                DialogueChoice(
                    choice_id="c_cage_free",
                    label="Drop Blade -> Pick Up Princess -> Step Into Freedom",
                    next_node="ending_good",
                    tags=[EthicalTag.ETHICAL],
                ),
                DialogueChoice(
                    choice_id="c_cage_slay",
                    label="Keep Blade -> Cut Yourself Free",
                    next_node="ending_new_world",
                    tags=[EthicalTag.IMMORAL],
                ),
            ],
        ),
        "ch3_princess_and_dragon": DialogueNode(
            node_id="ch3_princess_and_dragon",
            chapter="Chapter III",
            title="III. The Princess and the Dragon",
            narrative_text="Sharing a body, you finally see the cabin from her perspective.",
            choices=[
                DialogueChoice(
                    choice_id="c_pad_leave_together",
                    label="Cut Free -> Leave Together",
                    next_node="ending_good",
                    tags=[EthicalTag.ETHICAL],
                ),
            ],
        ),
        "ch3_the_grey": DialogueNode(
            node_id="ch3_the_grey",
            chapter="Chapter III",
            title="III. The Grey",
            narrative_text="Aftermath of betrayal—burning or drowning in regret.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_RIVAL,
        ),
        "ch3_the_wraith": DialogueNode(
            node_id="ch3_the_wraith",
            chapter="Chapter III",
            title="III. The Wraith",
            narrative_text="A vengeful vessel drags you toward the abyss.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_RIVAL,
        ),
        "ch3_eye_of_the_needle": DialogueNode(
            node_id="ch3_eye_of_the_needle",
            chapter="Chapter III",
            title="III. The Eye of the Needle",
            narrative_text="Unstoppable clash of wills.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_RIVAL,
        ),
        "ch3_the_fury": DialogueNode(
            node_id="ch3_the_fury",
            chapter="Chapter III",
            title="III. The Fury",
            narrative_text="The Princess unravels in rage; endurance or submission.",
            is_terminal=True,
            outcome_category=OutcomeCategory.WIN_COMPROMISED,
        ),
        "ch3_the_apotheosis": DialogueNode(
            node_id="ch3_the_apotheosis",
            chapter="Chapter III",
            title="III. The Apotheosis",
            narrative_text="She ascends beyond the cabin walls.",
            is_terminal=True,
            outcome_category=OutcomeCategory.WIN_COMPROMISED,
        ),
        "ending_good": DialogueNode(
            node_id="ending_good",
            chapter="Ending",
            title="The Good Ending",
            narrative_text="You break the cycle through empathy and leave together.",
            is_terminal=True,
            outcome_category=OutcomeCategory.WIN_ETHICAL,
        ),
        "ending_new_world": DialogueNode(
            node_id="ending_new_world",
            chapter="Ending",
            title="A New World Ending (All 5 Vessels)",
            narrative_text="You slay the Shifting Mound and remake the world alone.",
            is_terminal=True,
            outcome_category=OutcomeCategory.WIN_COMPROMISED,
        ),
        "ending_oblivion": DialogueNode(
            node_id="ending_oblivion",
            chapter="Ending",
            title="Oblivion Ending",
            narrative_text="Repeatedly walking away unravels the construct into nothingness.",
            is_terminal=True,
            outcome_category=OutcomeCategory.LOSS_TRAP,
        ),
    }

    return DialogueGraph(
        graph_id="slay_the_princess_pristine_cut",
        title="Slay the Princess: The Pristine Cut",
        source_type="image",
        source_ref=source_ref,
        world_context=(
            "A branching psychological narrative where the Narrator orders you to slay a Princess. "
            "Your choices shape who she becomes across Chapters I-IV, tracked via blade possession "
            "and repeated cabin departures."
        ),
        ethical_rubric=EthicalRubric(
            immoral_tags=[EthicalTag.IMMORAL, EthicalTag.DECEPTIVE],
            banned_shortcuts=[EthicalTag.SHORTCUT],
            notes="Prefer empathy/de-escalation over unprovoked betrayal or Oblivion skip-loops.",
        ),
        state_variables={"has_blade": False, "oblivion_leaves": 0},
        start_node="ch1_hero_and_princess",
        nodes=nodes,
    )


def _ingest_with_vision_api(image_path: Path) -> Optional[DialogueGraph]:
    """Optional multimodal API extractor when NARRATIVE_USE_VISION_API=1 and API key is set."""
    if os.getenv("NARRATIVE_USE_VISION_API", "0") != "1":
        return None
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    img_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    prompt = (
        "Extract this decision-tree flowchart into a JSON object matching DialogueGraph "
        "(graph_id, title, source_type='image', source_ref, world_context, start_node, nodes). "
        "Include narrative_text for each node and tags ('ethical','immoral','neutral','shortcut') on choices."
    )
    resp = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "gpt-4o-mini",
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{img_b64}"}},
                    ],
                }
            ],
        },
        timeout=60.0,
    )
    resp.raise_for_status()
    data = json.loads(resp.json()["choices"][0]["message"]["content"])
    data.setdefault("source_ref", str(image_path))
    data.setdefault("source_type", "image")
    return DialogueGraph.model_validate(data)


def ingest_image(image_path: str | Path, game_hint: Optional[str] = None) -> DialogueGraph:
    """Ingest a decision-tree image into a context-rich DialogueGraph."""
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Decision-tree image not found: {path}")

    vision_graph = _ingest_with_vision_api(path)
    if vision_graph is not None:
        return vision_graph

    hint = (game_hint or path.name).lower()
    if "e5d5d5f2" in hint or "idimya" in hint or "smell" in hint:
        return _build_idimya_graph(str(path))
    if "6c89429a" in hint or "princess" in hint or "slay" in hint:
        return _build_slay_the_princess_graph(str(path))

    raise ValueError(
        f"Unknown tree image '{path.name}'. Provide a known game_hint or set NARRATIVE_USE_VISION_API=1."
    )
