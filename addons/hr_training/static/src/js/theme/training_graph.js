/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { GraphRenderer } from "@web/views/graph/graph_renderer";
import { isTrainingModel } from "./training_theme";

/**
 * Charts in this module use the module's palette.
 *
 * Odoo picks series colours from a rainbow, which is fine everywhere else but
 * breaks the three-colour rule the rest of this app follows. A stacked report
 * would otherwise come out orange, green and red beside a blue dashboard.
 *
 * Scoped by model, so charts in every other app keep Odoo's own palette.
 */

// A blue ramp: distinguishable when several series stack, still one hue.
const RAMP = [
    "#1668dc", "#69a5f0", "#0b4fae", "#a8cbfb",
    "#2f7ce4", "#083a80", "#cfe2fd", "#4a94f8",
];

function shade(index) {
    return RAMP[index % RAMP.length];
}

patch(GraphRenderer.prototype, {
    getChartConfig() {
        const config = super.getChartConfig(...arguments);
        const metaData = this.model && this.model.metaData;
        if (!metaData || !isTrainingModel(metaData.resModel)) {
            return config;
        }
        for (const [index, dataset] of (config.data.datasets || []).entries()) {
            // Pie charts colour each slice, so the property holds an array.
            if (Array.isArray(dataset.backgroundColor)) {
                dataset.backgroundColor = dataset.backgroundColor.map((_, slice) => shade(slice));
            } else if (dataset.backgroundColor) {
                dataset.backgroundColor = shade(index);
            }
            if (Array.isArray(dataset.borderColor)) {
                dataset.borderColor = dataset.borderColor.map((_, slice) => shade(slice));
            } else if (dataset.borderColor) {
                dataset.borderColor = shade(index);
            }
        }
        return config;
    },
});
