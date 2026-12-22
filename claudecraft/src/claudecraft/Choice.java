package claudecraft;

import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Model and effort for one request. What the player orders, in the request or in the settings, always wins;
 * in automatic mode a small model reads the request and fills in the rest.
 *
 * @param model        alias for --model; empty = the account's default
 * @param modelImposed the player wants this model: it must not be swapped for another
 * @param effort       level for --effort; empty = default
 */
record Choice(String model, boolean modelImposed, String effort, boolean effortImposed, String reason) {
    static final String ROUTER = "haiku";
    static final int SECONDS = 30;
    static final Choice NONE = new Choice("", false, "", false, "");

    private static final Pattern ANSWER = Pattern.compile(
            "(?im)^\\W*(none|haiku|sonnet|opus|fable)\\W*\\|\\W*(none|low|medium|high|xhigh|max)\\W*\\|\\s*(.*)$");
    /** Orders are recognized in English and in French. A refusal just before the words that would otherwise be an order: "not with opus". */
    private static final String REFUSAL = "(?iuU)(\\b(?:pas|sans|jamais|not|never|without|don't|évite|evite)\\s+(?:[^\\s,;]+\\s+){0,1}?)?";
    private static final Pattern MODEL = Pattern.compile(REFUSAL
            + "\\b(?:avec|utilise[rsz]?|utilisant|prends|via|with|use|using|mod[eè]le|model)\\s+(?:(?:le|the)\\s+)?(?:(?:mod[eè]le|model)\\s+)?(?:claude\\s+)?"
            + "(haiku|sonnet|opus|fable)\\b");
    private static final Pattern REFUSED = Pattern.compile("(?iuU)\\b(?:pas|sans|jamais|not|never|without|don't|avoid|évite|evite)\\s+"
            + "(?:(?:avec|d'utiliser|utiliser|with|use|using|le|the|mod[eè]le|model|claude)\\s+){0,3}(haiku|sonnet|opus|fable)\\b");
    private static final String LEVELS = "(xhigh|very high|high|medium|low|max(?:imum|imal|imale)?|minimum|minimal|minimale|tr[eè]s [eé]lev[eé]|[eé]lev[eé]|moyen|faible)";
    private static final Pattern EFFORT = Pattern.compile(REFUSAL + "\\b(?:efforts?\\s+(?:au\\s+)?" + LEVELS + "|" + LEVELS + "\\s+effort)\\b");

    /** The model the player orders in the request, or null. Decided here, not by a model: an order is not a matter of opinion. */
    static String orderedModel(String request) {
        Matcher m = MODEL.matcher(request);
        String found = null;
        while (m.find()) if (m.group(1) == null) found = m.group(2).toLowerCase(Locale.ROOT);
        return found;
    }

    /** This choice without the models the player refuses in the request: the closest other one instead. The small model does not always obey. */
    Choice avoiding(String request) {
        List<String> refused = REFUSED.matcher(request).results().map(r -> r.group(1).toLowerCase(Locale.ROOT)).toList();
        if (!refused.contains(model)) return this;
        List<String> others = switch (model) {
            case "opus" -> List.of("sonnet", "haiku");
            case "sonnet" -> List.of("opus", "haiku");
            default -> List.of("sonnet", "opus");
        };
        return new Choice(others.stream().filter(o -> !refused.contains(o)).findFirst().orElse(""), modelImposed, effort, effortImposed, reason);
    }

    /** The effort the player orders in the request, or null. */
    static String orderedEffort(String request) {
        Matcher m = EFFORT.matcher(request);
        String found = null;
        while (m.find()) if (m.group(1) == null) found = level(m.group(2) != null ? m.group(2) : m.group(3));
        return found;
    }

    private static String level(String word) {
        String w = word.toLowerCase(Locale.ROOT).replace('é', 'e').replace('è', 'e');
        if (w.startsWith("max")) return "max";
        if (w.startsWith("min") || w.equals("faible")) return "low";
        return switch (w) {
            case "moyen" -> "medium";
            case "eleve" -> "high";
            case "very high", "tres eleve" -> "xhigh";
            default -> w;
        };
    }

    /** @param fixedModel model already decided, or null */
    static String question(String request, String construction, String lastModel, String fixedModel) {
        return "Current construction: " + (construction == null ? "none" : construction)
                + "\nModel of the last creation: " + (lastModel == null ? "none" : lastModel)
                + (fixedModel == null ? "" : "\nModel already imposed by the player: " + (fixedModel.isEmpty() ? "the account's" : fixedModel)
                + " (choose only the effort, but keep the format)")
                + "\n<request>\n" + request + "\n</request>";
    }

    /** Reads the answer of the small model; NONE for a plain question or when it makes no sense. */
    static Choice parse(String answer) {
        Matcher m = ANSWER.matcher(answer);
        if (!m.find() || m.group(1).equalsIgnoreCase("none")) return NONE;
        String model = m.group(1).toLowerCase(Locale.ROOT), effort = m.group(2).toLowerCase(Locale.ROOT), reason = m.group(3).replace("§", "").strip();
        // The costliest settings are never picked without being asked for.
        if (model.equals("fable")) model = "opus";
        if (effort.equals("max")) effort = "xhigh";
        if (effort.equals("none")) effort = "";
        return new Choice(model, false, effort, false, reason.length() > 60 ? reason.substring(0, 60) + "..." : reason);
    }

    /** This choice, with what the player decided put back in; null = left to Claude. */
    Choice with(String wantedModel, String wantedEffort) {
        return new Choice(wantedModel != null ? wantedModel : model, wantedModel != null,
                wantedEffort != null ? wantedEffort : effort, wantedEffort != null, reason);
    }
}
