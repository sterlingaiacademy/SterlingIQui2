"""Newer faculty tools, each a Flask blueprint in its own module:

    syllabus.py    My Syllabus: upload/paste once, reuse units, topics and COs everywhere
    references.py  References: real papers (OpenAlex), background (Wikipedia), AI web search
    rubric.py      Rubric Builder: assignment brief -> analytic rubric
    ask.py         Google-style query bar: suggestions as you type, query -> tool fields

All AI calls go through features/ai.py, which uses the app's shared key setup
(platform_core.llm_client), so these tools work as soon as a provider key is configured.
"""


def register_features(app) -> None:
    from features.ask import bp as ask_bp
    from features.references import bp as references_bp
    from features.rubric import bp as rubric_bp
    from features.syllabus import bp as syllabus_bp

    app.register_blueprint(syllabus_bp)
    app.register_blueprint(references_bp)
    app.register_blueprint(rubric_bp)
    app.register_blueprint(ask_bp)
