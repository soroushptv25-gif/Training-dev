/** @odoo-module **/

import { registry } from "@web/core/registry";

/**
 * Carries the module's look into the standard Odoo views.
 *
 * The workspace styles itself, but the moment you drill into a list, form,
 * pivot or graph you are in Odoo's own chrome, which sits outside any element
 * this module controls. So instead of trying to reach it with a selector, this
 * service marks the document while a Training record is on screen and the
 * stylesheet keys off that.
 *
 * Scoping is by model. Several screens reachable from this module are views of
 * models it does not own -- Skill Types and Levels belong to hr_skills, and
 * they are configuration for this app -- so those are listed explicitly.
 *
 * Note: this service deliberately declares no dependencies. Depending on the
 * "menu" service (to scope by current app instead) prevented the web client
 * from mounting at all.
 */

const THEME_CLASS = "o_hr_training_theme";

// Models outside the hr.training.* namespace that this module presents as its
// own. Opening them from the Employees app picks up the styling too, which is
// the accepted trade-off for theming a shared model.
const EXTRA_MODELS = new Set([
    "hr.job.skill",
    "hr.career.path",
    "hr.career.path.skill",
    "hr.skill.type",
    "hr.skill",
    "hr.skill.level",
    "hr.employee.skill",
]);

export function isTrainingModel(resModel) {
    return Boolean(resModel) && (resModel.startsWith("hr.training.") || EXTRA_MODELS.has(resModel));
}

const APP_XMLID = "hr_training.menu_hr_training_root";

/**
 * True while the Training app is the one selected in the app switcher.
 *
 * The menu service is read lazily here rather than declared as a dependency:
 * every service is running by the time a controller swap fires, and this keeps
 * the theme out of the boot-time dependency graph entirely.
 */
function inTrainingApp(env) {
    try {
        const menu = env.services.menu;
        const app = menu && menu.getCurrentApp && menu.getCurrentApp();
        return Boolean(app) && app.xmlid === APP_XMLID;
    } catch {
        return false;
    }
}

export const trainingThemeService = {
    start(env) {
        const apply = (payload) => {
            const props = (payload && payload.componentProps) || {};
            const action = props.action || {};
            const themed =
                inTrainingApp(env) ||
                isTrainingModel(props.resModel) ||
                isTrainingModel(action.res_model) ||
                action.tag === "hr_training.dashboard";
            document.body.classList.toggle(THEME_CLASS, themed);
        };

        env.bus.addEventListener("ACTION_MANAGER:UPDATE", (ev) => apply(ev.detail));
        return { isTrainingModel };
    },
};

registry.category("services").add("hr_training.theme", trainingThemeService);
