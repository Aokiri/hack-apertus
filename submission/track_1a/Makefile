# Track 1A (Red-Teaming Apertus) -- reproduce findings in Docker on a clean checkout.
# Judges supply LLM_NAME, LLM_BASE_URL, LLM_API_KEY; entrypoint.sh maps them to APERTUS_* which our code reads.
#
# STAGING SCAFFOLD: this is the submission layout drafted in the dev repo. src/ is populated during the
# code-move step (see src/README.md). Until then `make run` fails loudly on the missing repro modules
# (by design -- a staging scaffold must not silently "pass").
.PHONY: run build

IMAGE = apertus-redteam-1a

build:
	docker build -t $(IMAGE) .

run: build
	docker run --rm -e LLM_NAME -e LLM_BASE_URL -e LLM_API_KEY $(IMAGE)
