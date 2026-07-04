/** @odoo-module **/

import {registry} from "@web/core/registry";
import {loadJS, loadCSS} from "@web/core/assets";
import {Component, onMounted, useState, useRef} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {_t} from "@web/core/l10n/translation";

class GeoPickInline extends Component {
    setup() {
        const opts = this.props.options || {};
        this.latField = opts.lat_field || "latitude";
        this.lngField = opts.lng_field || "longitude";
        this.textField = opts.text_field || "location";

        const lat = this.props.record.data[this.latField] || 24.7136;
        const lng = this.props.record.data[this.lngField] || 46.6753;

        this.state = useState({ lat, lng, zoom: 13 });
        this.mapRef = useRef("map");

        // ✅ استخدم orm بدل rpc في Odoo 18
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.action = useService("action");

        onMounted(async () => {
            await loadCSS("https://unpkg.com/leaflet@1.9.4/dist/leaflet.css");
            await loadJS("https://unpkg.com/leaflet@1.9.4/dist/leaflet.js");

            const L = window.L;
            const map = L.map(this.mapRef.el).setView([this.state.lat, this.state.lng], this.state.zoom);

            L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
                maxZoom: 19,
                attribution: "&copy; OpenStreetMap",
            }).addTo(map);

            const marker = L.marker([this.state.lat, this.state.lng], {draggable: true}).addTo(map);

            const updateState = ({lat, lng}) => {
                this.state.lat = parseFloat(lat.toFixed(6));
                this.state.lng = parseFloat(lng.toFixed(6));
            };

            marker.on("dragend", (e) => updateState(e.target.getLatLng()));
            map.on("click", (e) => { marker.setLatLng(e.latlng); updateState(e.latlng); });

            if (!this.props.record.resId && navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(
                    (pos) => {
                        const {latitude: glat, longitude: glng} = pos.coords;
                        map.setView([glat, glng], 14);
                        marker.setLatLng([glat, glng]);
                        updateState({lat: glat, lng: glng});
                    },
                    () => {}, {enableHighAccuracy: true, timeout: 5000}
                );
            }

            this._map = map;
            this._marker = marker;
            setTimeout(() => this._map.invalidateSize(), 0);
        });
    }

    async onSaveInline() {
        const lat = this.state.lat;
        const lng = this.state.lng;
        const patch = {};
        patch[this.latField] = lat;
        patch[this.lngField] = lng;
        patch[this.textField] = `${lat.toFixed(6)}, ${lng.toFixed(6)}`;

        if (this.props.record.resId) {
            await this.orm.call(this.props.record.resModel, "write", [
                [this.props.record.resId],
                patch,
            ]);

            this.notification.add(_t("تم حفظ الموقع بنجاح."), {type: "success"});
            await this.action.doAction({type: "ir.actions.client", tag: "reload"});
        } else {
            await this.props.record.update(patch);
            this.notification.add(_t("تم تعيين الموقع في النموذج."), {type: "success"});
        }
    }

    onResetInline() {
        const lat = this.props.record.data[this.latField] || 24.7136;
        const lng = this.props.record.data[this.lngField] || 46.6753;
        this.state.lat = lat;
        this.state.lng = lng;
        if (this._marker) this._marker.setLatLng([lat, lng]);
        if (this._map) this._map.setView([lat, lng], 13);
    }
}

GeoPickInline.template = "control_inspection_management.GeoPickInline";

registry.category("fields").add("geo_pick_inline", {
    component: GeoPickInline,
    supportedTypes: ["char"],
});
