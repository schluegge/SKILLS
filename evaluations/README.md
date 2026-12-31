# Evaluate behavior independently

Run each public scenario in fresh contexts with the previous and candidate versions. Use the same model, tools, time budget and fixtures. Withhold the rubric and expected outputs from the agent. Record observed actions, sources, unnecessary steps and cost. Include unrelated holdouts selected independently of the author. Never treat a structural pass as evidence of improved judgment.

Keep raw evidence outside the checkout. For each scenario ID provide before and after objects with a boolean passed and a nonempty evidence string summarizing observations. Run `python3 automation/manage.py score /absolute/path/to/results.json`. Missing cases or regressions fail. Compare total passes and cost before accepting an improvement claim. Failed or untested cases must be disclosed. Review changes to rubrics separately from the candidate skill.
