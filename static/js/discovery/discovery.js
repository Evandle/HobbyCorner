// Discovery feature. Enhancements only: the pages work without any of this.
// 1. Forms marked data-confirm ask first, using the native <dialog>.
// 2. After a submit, the buttons lock so a double-tap can't post twice.
document.addEventListener("DOMContentLoaded", function () {
    const dialog = document.getElementById("confirm-dialog");
    const message = document.getElementById("confirm-dialog-message");
    let pendingForm = null;

    // Lock AFTER the browser has read the form. A button disabled during the
    // submit event is left out of the form data, which would lose the answer
    // the person just chose (going / interested).
    function lockButtons(form) {
        setTimeout(function () {
            form.querySelectorAll("button").forEach(function (button) { button.disabled = true; });
        }, 0);
    }

    document.querySelectorAll("form[method='post']").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            const needsConfirm = form.dataset.confirm && dialog && typeof dialog.showModal === "function";
            if (needsConfirm) {
                event.preventDefault();
                pendingForm = form;
                message.textContent = form.dataset.confirm;
                dialog.returnValue = "";   // a stale "confirm" must never survive an Esc
                dialog.showModal();
                return;
            }
            if (form.checkValidity()) { lockButtons(form); }
        });
    });

    if (dialog) {
        dialog.addEventListener("close", function () {
            if (dialog.returnValue === "confirm" && pendingForm) {
                pendingForm.submit();
                lockButtons(pendingForm);
            }
            pendingForm = null;
        });
    }

    // Back button restores the page with the buttons still locked; undo that.
    window.addEventListener("pageshow", function (event) {
        if (event.persisted) {
            document.querySelectorAll("form button:disabled").forEach(function (button) { button.disabled = false; });
        }
    });
});
