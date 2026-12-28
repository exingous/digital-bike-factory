"""Throwaway (DBF-1512). Shared by the scripts here."""
import json, math, statistics as st, sys, time
from pathlib import Path
from bikefactory.factory import Factory, load_factory
from bikefactory.rules import method_called
from bikefactory.runs import Runs
from bikefactory.simulator import play_games

SMALL, MEGA = "data/factory-with-seasons.json", "data/mega-factory-with-seasons.json"

def factory(file, carts=None, places=None):
    """places: how many per machine at every step; 0 is no limit"""
    f = load_factory(Path(file))
    data = f.model_dump(mode="json")
    if carts: data["carts"]["number"] = carts
    if places is not None:
        if places: data["waiting_places_per_machine"] = {s: max(1, min(places, 99)) for s in data["waiting_places_per_machine"]}
        else: data["waiting_places_per_machine"] = {s: 99 for s in data["waiting_places_per_machine"]}
    return Factory.model_validate(data) if carts or places is not None else f

def diff(a, b, weeks=3):
    d = [(x - y) / weeks for x, y in zip(a, b)]
    return st.fmean(d), 1.96 * st.stdev(d) / math.sqrt(len(d))
