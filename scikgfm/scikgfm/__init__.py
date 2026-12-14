"""SciKGFM: a 168,705-parameter knowledge-graph foundation model for zero-shot relation completion
on scientific graphs, built on the ULTRA architecture.

    from scikgfm.model import load_model
    from scikgfm.inference import load_tsv, predict

    model = load_model("F")                 # the released fold-F checkpoint
    g = load_tsv("my_graph.tsv")            # head<TAB>relation<TAB>tail
    out = predict(model, g, head=g.ent_text.index("mat:sio2"), rel=g.rel_text.index("has_bandgap"))
"""
__all__ = ["paths", "model", "inference"]
