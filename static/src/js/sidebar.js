/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { WebClient } from "@web/webclient/webclient";

console.log("✅ Sidebar JS loaded");

patch(WebClient.prototype, {
    async start() {
        console.log("✅ Sidebar JS running");

        // Run Odoo's original start method
        await this._super(...arguments);

        // Remove Odoo default top navbar
        const topNav = document.querySelector(".o_main_navbar");
        if (topNav) {
            topNav.remove();
            console.log("✅ Top navbar removed");
        }

        // Create your sidebar
        const sidebar = document.createElement("div");
        sidebar.classList.add("my_custom_sidebar");
        sidebar.innerHTML = `
            <ul>
                <li><a href="#" data-action="exam_management.action_exam_list">📘 Exams</a></li>
                <li><a href="#" data-action="exam_management.action_exam_taker">🧑‍🎓 Takers</a></li>
                <li><a href="#" data-action="exam_management.action_exam_result">📄 Results</a></li>
                <li><a href="#" data-action="exam_management.action_exam_question_display">🧾 User View</a></li>
                <li><a href="#" data-action="exam_management.action_exam_question_bank">🗃️ Question Bank</a></li>
            </ul>
        `;

        sidebar.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            bottom: 0;
            width: 220px;
            background-color: #2c3e50;
            padding: 20px;
            overflow-y: auto;
            color: white;
            font-family: "Segoe UI", Tahoma, Geneva, Verdana, sans-serif;
            z-index: 1000;
        `;

        // Style and bind click actions
        sidebar.querySelectorAll('a').forEach(link => {
            link.style.color = 'white';
            link.style.textDecoration = 'none';
            link.style.display = 'block';
            link.style.padding = '10px 15px';
            link.style.borderRadius = '4px';
            link.style.marginBottom = '10px';

            link.addEventListener('mouseenter', () => link.style.backgroundColor = '#34495e');
            link.addEventListener('mouseleave', () => link.style.backgroundColor = 'transparent');

            link.addEventListener('click', (ev) => {
                ev.preventDefault();
                const actionId = link.getAttribute('data-action');
                if (actionId && this.env?.services?.action) {
                    this.env.services.action.doAction(actionId);
                } else {
                    console.warn("❌ Action not found:", actionId);
                }
            });
        });

        // Adjust layout so content doesn't get hidden behind sidebar
        const main = document.querySelector("main.o_main_content");
        if (main) {
            main.style.marginLeft = "240px";
        }

        // Insert sidebar before main content
        const app = document.querySelector("div.o_main_content");
        if (app?.parentNode) {
            app.parentNode.insertBefore(sidebar, app);
            console.log("✅ Sidebar inserted");
        } else {
            console.warn("❌ Could not insert sidebar");
        }
    },
});
