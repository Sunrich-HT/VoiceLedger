PYTHON ?= python3
SKILL_DIR := skills/voiceledger
BUILD_DIR := build/demo

.PHONY: test validate demo clean

test:
	$(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) tests/validate_skill.py

validate:
	$(PYTHON) tests/validate_skill.py

demo:
	mkdir -p $(BUILD_DIR)
	$(PYTHON) $(SKILL_DIR)/scripts/build_profile.py --kind author --name demo-author --input-dir examples/author-corpus --output $(BUILD_DIR)/author-profile.json
	$(PYTHON) $(SKILL_DIR)/scripts/build_profile.py --kind target --name demo-target --input-dir examples/target-corpus --output $(BUILD_DIR)/target-profile.json
	$(PYTHON) $(SKILL_DIR)/scripts/analyze.py examples/draft.md --author-profile $(BUILD_DIR)/author-profile.json --target-profile $(BUILD_DIR)/target-profile.json --signals examples/detector-signals.json --json $(BUILD_DIR)/report.json --markdown $(BUILD_DIR)/report.md
	$(PYTHON) $(SKILL_DIR)/scripts/fuse_signals.py examples/detector-signals.json --text-characters 4200 --output $(BUILD_DIR)/generation-evidence.json
	$(PYTHON) $(SKILL_DIR)/scripts/voice_card.py $(BUILD_DIR)/report.json --author-profile $(BUILD_DIR)/author-profile.json --output $(BUILD_DIR)/voice-card.html

clean:
	rm -rf build
