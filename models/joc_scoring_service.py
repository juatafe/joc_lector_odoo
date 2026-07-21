# -*- coding: utf-8 -*-

from odoo import api, models


class JocLectorScoringService(models.AbstractModel):
    _name = "joc.lector.scoring.service"
    _description = "Regles centrals de puntuació lectora"

    RULE_VERSION = "2026.2"
    READING_POINTS = 2

    @api.model
    def challenge_rule(self, scoring_type, required_items=0):
        count = max(0, int(required_items or 0))
        if scoring_type == "colleccio":
            per_item, completion = 1, count
        elif scoring_type == "lectures_concretes":
            per_item, completion = 5, 15
        elif scoring_type == "atrapa_bandera":
            per_item, completion = 5, 20
        elif scoring_type == "enigma":
            per_item, completion = 0, 15
        elif scoring_type == "bingo":
            return {
                "points_per_item": 0,
                "completion_bonus": 108,
                "maximum_points": 126,
                "line_points": 18,
                "full_points": 108,
                "version": self.RULE_VERSION,
            }
        else:
            per_item, completion = 0, 20
        return {
            "reading_points_per_item": self.READING_POINTS,
            "points_per_item": per_item,
            "completion_bonus": completion,
            "maximum_points": per_item * count + completion,
            "line_points": 0,
            "full_points": 0,
            "version": self.RULE_VERSION,
        }
