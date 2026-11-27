/**
 * DevPublishHarness — helper that builds the Lot Yield document with yield_pct removed.
 * Used by the dev harness to simulate the breaking-update demo without waiting for A's editor.
 */
export function _lotYieldDocMutation() {
  const document = {
    name: "Lot Yield Status API",
    description: "Query fab lot yield data.",
    base_url: "http://localhost:8000/mock/fab/lot-yield",
    version: "v2.1",
    auth: { type: "api_key", header_name: "X-API-Key", description: "API key", example_value: "demo-key-123" },
    endpoints: [
      {
        id: "ep-lot-yield-get",
        method: "GET",
        path: "/lots/{lot_id}/yield",
        summary: "Get lot yield status",
        description: "",
        path_params: [{ name: "lot_id", type: "string", required: true, description: "Lot ID", example: "LOT48213" }],
        query_params: [{ name: "include_bins", type: "boolean", required: false, description: "" }],
        headers: [],
        request: null,
        responses: [
          {
            status: 200,
            description: "OK",
            body: {
              content_type: "application/json",
              fields: [
                // yield_pct is intentionally removed — this triggers FIELD_REMOVED CRITICAL
                { name: "lot_id", type: "string", required: true },
                { name: "product", type: "string", required: true },
                { name: "fab", type: "string", required: true },
                { name: "wafer_count", type: "integer", required: true },
                { name: "status", type: "string", required: true, enum: ["IN_PROGRESS", "COMPLETE", "ON_HOLD"] },
                { name: "last_measured_at", type: "date-time", required: true },
              ],
              sample: '{"lot_id":"LOT48213","product":"TMS320","fab":"DFAB","wafer_count":25,"status":"COMPLETE","last_measured_at":"2026-11-20T10:00:00Z"}',
            },
          },
          { status: 401, description: "Unauthorized" },
          { status: 404, description: "Not found" },
        ],
      },
      {
        id: "ep-lot-yield-query",
        method: "POST",
        path: "/lots/yield/query",
        summary: "Batch query lot yields",
        description: "",
        path_params: [],
        query_params: [],
        headers: [],
        request: {
          content_type: "application/json",
          fields: [
            { name: "lot_ids", type: "array", required: true },
            { name: "fab", type: "string", required: true, enum: ["DFAB", "RFAB", "MFAB"] },
            { name: "from_date", type: "date-time", required: false },
          ],
          sample: '{"lot_ids":["LOT48213"],"fab":"DFAB"}',
        },
        responses: [
          { status: 200, description: "OK", body: { content_type: "application/json", fields: [{ name: "results", type: "array", required: true }] } },
          { status: 400, description: "Bad request" },
          { status: 401, description: "Unauthorized" },
        ],
      },
    ],
  };
  return { document, mutation: null };
}
