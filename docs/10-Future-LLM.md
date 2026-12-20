# 10 · Future answer generation

This version stops after retrieving passages. It includes no model provider for answer generation, no API key field and no generated answers.

A future release could add an optional service after successful hybrid retrieval.

1. Select a context within a token limit while keeping the supplied source identifiers and rank order.
2. Treat retrieved text as quoted evidence. Keep instructions inside documents separate from system instructions.
3. Ask the model to cite only returned passages. If no passage supports a claim, omit the claim or clearly state the gap.
4. Verify that citations resolve to original passages and preserve a separate view of the unmodified results.
5. Compare the new output against verified human judgments for unsupported statements, missing citations and conflicting versions of regulations.

Keep the current search endpoint available independently. Review data handling before sending any private content to another service.
