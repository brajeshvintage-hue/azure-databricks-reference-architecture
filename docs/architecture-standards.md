# Architecture design and diagram standards

Use original diagrams based on documented Azure and Databricks capabilities. Use official SVG service icons without altering their appearance. Use SVG for publication and retain editable source where practical. PNG exports are optional.

- Show subscription, resource group, VNet and subnet boundaries where relevant.
- Distinguish management, control, compute and data planes.
- Label traffic direction, protocols and trust boundaries. Distinguish logical dependencies, authentication and actual data paths in the legend.
- Use symbolic address ranges and resource names only.
- Cite the source for each material architectural decision; link official reference diagrams rather than copying them without checking reuse terms.
- Identify assumptions, regional constraints and untested configurations.

## Official references

- [Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/)
- [Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/)
- [Azure Databricks documentation](https://learn.microsoft.com/en-us/azure/databricks/)

## Review gate

Verify icon provenance, diagram readability, DNS resolution, routing and return paths, identity boundaries, storage authorization, and deployment validation status before publication as a completed reference design.

## Architecture decision record template

Use the scenario-based review tables in the [12 architecture chapters](../README.md#12-architecture-views) to initiate a design discussion. Their reference recommendations are conditional, not approved client decisions. Record an ADR when a choice affects security, network topology, identity, compute, governance, cost or operational ownership.

| Field | What to capture |
|---|---|
| Decision ID / title | Unique identifier and design question; link the relevant architecture chapter and diagram. |
| Status | Proposed, accepted, rejected, deferred, or superseded; approval is explicit, not inferred from this reference. |
| Context and drivers | Business workload, data classification, constraints, dependencies, compliance, SLO, recovery and cost requirements as relevant. |
| Considered options | Feasible alternatives, including retaining the current design where appropriate. Explain benefits, limitations, cost and operational/security implications. |
| Decision and rationale | Selected option and why it meets the requirements; document any assumptions and exceptions. |
| Consequences and risks | Changes in failure domains, access boundaries, performance, cost and operational ownership; mitigations and outstanding questions. |
| Validation / acceptance | Specific success and denial tests, required evidence, dependencies, and change or recovery conditions before adoption. |
| Owner and approver | Responsible design owner, validation owner, relevant security/network/data owners, review date and expiry/revisit trigger. |

### Example (illustrative, proposed)

- **ADR:** Private connectivity for classic compute to ADLS Gen2.
- **Context:** Production data must use an approved private destination; the network owner must decide whether inspection is required.
- **Options:** DFS/Blob private endpoints; service endpoint with selected networks; restricted public egress. Alternatives exposing a public destination do not meet a strict private-address requirement.
- **Reference decision:** Choose the required private endpoint subresources, integrate private DNS and explicitly review effective routes. If mandatory inspection is required, design and test supported endpoint routing/policies rather than assuming a default UDR is sufficient.
- **Consequences:** Endpoint and DNS lifecycle ownership, additional network/endpoint costs, and potential routing complexity.
- **Acceptance:** Intended private DNS answers, approved connections, permitted read/write and denied unauthorized access, effective route and inspection evidence where required.
- **Status:** Proposed; IPAM, network, data and security ownership and target-environment validation remain open.

Do not record actual client identifiers, confidential network addresses, secrets or unredacted evidence in this public reference.
