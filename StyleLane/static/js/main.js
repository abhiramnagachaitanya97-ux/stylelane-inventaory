/**
 * StyleLane Frontend Interactivity
 * Handles mobile sidebar, modal prefill bindings, demo credential quick-fill, and client-side search.
 */

document.addEventListener("DOMContentLoaded", () => {
    // Mobile sidebar toggle
    const sidebar = document.getElementById("slSidebar");
    const backdrop = document.getElementById("slSidebarBackdrop");
    const toggleBtn = document.getElementById("slSidebarToggle");

    if (toggleBtn && sidebar && backdrop) {
        const closeSidebar = () => {
            sidebar.classList.remove("open");
            backdrop.classList.remove("open");
        };
        toggleBtn.addEventListener("click", () => {
            sidebar.classList.toggle("open");
            backdrop.classList.toggle("open");
        });
        backdrop.addEventListener("click", closeSidebar);
    }

    // Auto-dismiss flash alerts after 5 seconds
    document.querySelectorAll(".alert.sl-auto-dismiss").forEach((alertEl) => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
            bsAlert.close();
        }, 5000);
    });

    // Demo login quick-fill buttons
    document.querySelectorAll("[data-demo-user]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const userInput = document.getElementById("loginUsername");
            const passInput = document.getElementById("loginPassword");
            if (userInput && passInput) {
                userInput.value = btn.dataset.demoUser;
                passInput.value = btn.dataset.demoPass;
                userInput.focus();
            }
        });
    });

    // Product Edit Modal population
    const editProductModal = document.getElementById("editProductModal");
    if (editProductModal) {
        editProductModal.addEventListener("show.bs.modal", (event) => {
            const btn = event.relatedTarget;
            if (!btn) return;
            const form = document.getElementById("editProductForm");
            form.action = `/products/${btn.dataset.id}/edit`;
            document.getElementById("editProdName").value = btn.dataset.name || "";
            document.getElementById("editProdSku").value = btn.dataset.sku || "";
            document.getElementById("editProdCategory").value = btn.dataset.category || "";
            document.getElementById("editProdPrice").value = btn.dataset.price || "";
            document.getElementById("editProdMinStock").value = btn.dataset.minStock || "10";
            document.getElementById("editProdDesc").value = btn.dataset.description || "";
        });
    }

    // Stock Adjustment Modal population
    const adjustStockModal = document.getElementById("adjustStockModal");
    if (adjustStockModal) {
        adjustStockModal.addEventListener("show.bs.modal", (event) => {
            const btn = event.relatedTarget;
            if (!btn) return;
            if (btn.dataset.storeId) {
                document.getElementById("adjStoreId").value = btn.dataset.storeId;
            }
            if (btn.dataset.productId) {
                document.getElementById("adjProductId").value = btn.dataset.productId;
            }
            if (btn.dataset.quantity !== undefined) {
                document.getElementById("adjQuantity").value = btn.dataset.quantity;
            }
            const labelEl = document.getElementById("adjContextLabel");
            if (labelEl && btn.dataset.productName) {
                labelEl.textContent = `${btn.dataset.productName} at ${btn.dataset.storeName}`;
            } else if (labelEl) {
                labelEl.textContent = "Select store, product, and new stock level";
            }
        });
    }

    // Store Edit Modal population
    const editStoreModal = document.getElementById("editStoreModal");
    if (editStoreModal) {
        editStoreModal.addEventListener("show.bs.modal", (event) => {
            const btn = event.relatedTarget;
            if (!btn) return;
            const form = document.getElementById("editStoreForm");
            form.action = `/stores/${btn.dataset.id}/edit`;
            document.getElementById("editStoreName").value = btn.dataset.name || "";
            document.getElementById("editStoreCode").value = btn.dataset.code || "";
            document.getElementById("editStoreLocation").value = btn.dataset.location || "";
            document.getElementById("editStoreManager").value = btn.dataset.manager || "";
            document.getElementById("editStorePhone").value = btn.dataset.phone || "";
            document.getElementById("editStoreEmail").value = btn.dataset.email || "";
            document.getElementById("editStoreStatus").value = btn.dataset.status || "active";
        });
    }

    // User Edit Modal population
    const editUserModal = document.getElementById("editUserModal");
    if (editUserModal) {
        editUserModal.addEventListener("show.bs.modal", (event) => {
            const btn = event.relatedTarget;
            if (!btn) return;
            const form = document.getElementById("editUserForm");
            form.action = `/users/${btn.dataset.id}/update`;
            document.getElementById("editUserFullName").value = btn.dataset.fullName || "";
            document.getElementById("editUserEmail").value = btn.dataset.email || "";
            document.getElementById("editUserRole").value = btn.dataset.role || "store_manager";
            document.getElementById("editUserStore").value = btn.dataset.storeId || "";
            document.getElementById("editUserActive").value = btn.dataset.isActive === "True" || btn.dataset.isActive === "true" ? "true" : "false";
            document.getElementById("editUserPassword").value = "";
        });
    }

    // Bootstrap form validation
    document.querySelectorAll("form.needs-validation").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add("was-validated");
        });
    });
});
