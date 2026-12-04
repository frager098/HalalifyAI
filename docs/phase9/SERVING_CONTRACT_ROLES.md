# Serving and feature specification contracts

`configs/phase9_serving_contract_v1.json` is the active serving contract,
formerly named `phase9_inference_contract_v2.json`. Its schema version remains
2 because that field identifies the JSON structure, not the artifact name.
Active code and tests use the new path.

`configs/phase9_inference_contract_v1.json` is the legacy-named frozen model
feature specification. Preserve its path and bytes for existing training and
package provenance. The service checks its SHA-256 against the serving
contract before inference, and checks serving feature orders against package
manifests. Deploy both contracts and the required runtime metadata.

Feature reconstruction input failures raise `FeatureInputError`, a ValueError
subclass. The route maps this exception to 422 `PREDICTION_INPUT_INVALID`.
Package/configuration failures continue to return 503 `MODEL_UNAVAILABLE`.
The route never returns raw exception text.
