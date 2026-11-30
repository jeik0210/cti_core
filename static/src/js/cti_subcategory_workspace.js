/** @odoo-module **/

document.addEventListener('click', (event) => {
    const sidebarToggle = event.target.closest('[data-cti-sidebar-toggle]');
    if (sidebarToggle) {
        const workspace = sidebarToggle.closest('.o_cti_subcategory_workspace');
        if (workspace) {
            const collapsed = workspace.classList.toggle('is-sidebar-collapsed');
            const label = collapsed ? 'Expandir menú' : 'Contraer menú';
            sidebarToggle.setAttribute('aria-expanded', String(!collapsed));
            sidebarToggle.setAttribute('aria-label', label);
            sidebarToggle.title = label;
            const icon = sidebarToggle.querySelector('i');
            icon.classList.toggle('fa-angle-double-left', !collapsed);
            icon.classList.toggle('fa-angle-double-right', collapsed);
        }
        return;
    }

    const groupToggle = event.target.closest('[data-cti-group-toggle]');
    if (groupToggle) {
        const menu = document.getElementById(groupToggle.dataset.ctiGroupToggle);
        if (menu) {
            const expanded = groupToggle.getAttribute('aria-expanded') === 'true';
            groupToggle.setAttribute('aria-expanded', String(!expanded));
            menu.hidden = expanded;
            const indicator = groupToggle.querySelector('.o_cti_workspace_group_indicator');
            if (indicator) {
                indicator.classList.toggle('fa-plus-square-o', expanded);
                indicator.classList.toggle('fa-minus-square-o', !expanded);
            }
        }
        return;
    }
    const button = event.target.closest('[data-cti-panel]');
    if (!button) {
        return;
    }

    const workspace = button.closest('.o_cti_subcategory_workspace');
    if (!workspace) {
        return;
    }

    const selectedPanel = button.dataset.ctiPanel;
    workspace.querySelectorAll('[data-cti-panel]').forEach((item) => {
        const selected = item === button;
        item.classList.toggle('active', selected);
        item.setAttribute('aria-expanded', String(selected));
    });
    workspace.querySelectorAll('[data-cti-content]').forEach((panel) => {
        panel.hidden = panel.dataset.ctiContent !== selectedPanel;
    });
});

document.addEventListener('submit', async (event) => {
    const form = event.target;
    if (!form.matches('.o_cti_phone_form')) {
        return;
    }

    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const inputRow = form.querySelector('.o_cti_phone_input_row');
    const oldFeedback = form.querySelector('.o_cti_phone_ajax_feedback');
    const oldResults = form.querySelector('.o_cti_phone_results');
    oldFeedback?.remove();
    oldResults?.remove();

    const feedback = document.createElement('p');
    feedback.className = 'o_cti_phone_ajax_feedback';
    feedback.setAttribute('role', 'status');
    feedback.textContent = 'Consultando PhoneInfoga…';
    inputRow.insertAdjacentElement('afterend', feedback);

    const originalLabel = button.textContent;
    button.disabled = true;
    button.textContent = 'Consultando…';
    form.setAttribute('aria-busy', 'true');

    try {
        const response = await fetch(form.action, {
            method: 'POST',
            body: new FormData(form),
            credentials: 'same-origin',
            headers: {
                'Accept': 'application/json',
                'X-Requested-With': 'XMLHttpRequest',
            },
        });
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || 'No se pudo completar la consulta.');
        }

        if (data.error) {
            feedback.classList.add('text-danger');
            feedback.textContent = data.error;
            return;
        }

        feedback.textContent = data.results?.length
            ? 'Consulta completada.'
            : 'La consulta terminó sin datos para mostrar.';
        if (data.results?.length) {
            const results = document.createElement('div');
            results.className = 'o_cti_phone_results mt-4';
            const heading = document.createElement('h3');
            heading.textContent = 'Resultado:';
            results.appendChild(heading);

            const responsive = document.createElement('div');
            responsive.className = 'table-responsive';
            const table = document.createElement('table');
            table.className = 'table table-sm table-striped align-middle';
            table.innerHTML = '<thead><tr><th scope="col">Dato</th><th scope="col">Resultado</th></tr></thead>';
            const body = document.createElement('tbody');
            data.results.forEach(([key, value]) => {
                const row = document.createElement('tr');
                const label = document.createElement('th');
                label.scope = 'row';
                label.textContent = key;
                const result = document.createElement('td');
                if (key === 'Válido') {
                    const indicator = document.createElement('i');
                    indicator.className = `fa fa-circle ${value === 'Sí' ? 'text-success' : 'text-danger'} me-2`;
                    indicator.setAttribute('aria-hidden', 'true');
                    result.appendChild(indicator);
                }

                const resultText = document.createElement('span');
                resultText.textContent = value;
                result.appendChild(resultText);
                row.append(label, result);
                body.appendChild(row);
            });
            table.appendChild(body);
            responsive.appendChild(table);
            results.appendChild(responsive);
            feedback.insertAdjacentElement('afterend', results);
        }
    } catch (error) {
        feedback.classList.add('text-danger');
        feedback.textContent = error.message || 'No se pudo completar la consulta.';
    } finally {
        button.disabled = false;
        button.textContent = originalLabel;
        form.removeAttribute('aria-busy');
    }
});

