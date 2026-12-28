"""Fixed plain-English explanations. Eight categories need eight texts, not a generative model."""
INFO = {
    "Limitation of liability": ("#C00000", "The provider limits or excludes its responsibility if something goes wrong.", "You may have little or no compensation for losses caused by the service."),
    "Unilateral termination": ("#C55A11", "The provider can suspend or close your account on its own decision.", "Check whether notice or a reason is required, and what happens to your data or balance."),
    "Unilateral change": ("#7F6000", "The provider can change the terms or the service on its own decision.", "Check whether you are told in advance and can leave without a penalty."),
    "Content removal": ("#548235", "The provider can remove or change your content.", "Check whether a reason, a notice or an appeal is offered."),
    "Contract by using": ("#2E75B6", "You are treated as accepting the contract just by using the service.", "You could be bound without ever clicking 'I agree'."),
    "Choice of law": ("#1F4E79", "A specific country's or state's law governs the contract.", "It may differ from the consumer law of the place where you live."),
    "Jurisdiction": ("#7030A0", "Disputes must go to courts in a specific place.", "Going to court there could be costly or impractical for you."),
    "Arbitration": ("#A02B93", "Disputes go to private arbitration instead of a court.", "You may lose the right to a court case or to join a group claim."),
}
