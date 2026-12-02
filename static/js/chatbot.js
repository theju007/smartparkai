/* ==============================================
   SmartPark AI Assistant - frontend logic
   ============================================== */

(function () {
    "use strict";

    var root = document.getElementById("smartparkChat");
    if (!root) {
        return;
    }

    var btn = document.getElementById("smartparkChatBtn");
    var windowEl = document.getElementById("smartparkChatWindow");
    var closeBtn = document.getElementById("smartparkChatClose");
    var messagesEl = document.getElementById("smartparkChatMessages");
    var form = document.getElementById("smartparkChatForm");
    var textInput = document.getElementById("smartparkChatText");
    var typingEl = document.getElementById("smartparkTyping");

    var history = [];
    var busy = false;

    function isAuthenticated() {
        return root.getAttribute("data-authenticated") === "true";
    }

    function toggleWindow(open) {
        if (open) {
            windowEl.classList.add("open");
            windowEl.setAttribute("aria-hidden", "false");
            textInput.focus();
        } else {
            windowEl.classList.remove("open");
            windowEl.setAttribute("aria-hidden", "true");
        }
    }

    btn.addEventListener("click", function () {
        toggleWindow(!windowEl.classList.contains("open"));
    });

    closeBtn.addEventListener("click", function () {
        toggleWindow(false);
    });

    form.addEventListener("submit", function (event) {
        event.preventDefault();
        var text = textInput.value.trim();
        if (!text || busy) {
            return;
        }
        textInput.value = "";
        sendMessage(text);
    });

    function addQuickListeners() {
        var items = document.querySelectorAll(".smartpark-quick-item");
        Array.prototype.forEach.call(items, function (item) {
            item.addEventListener("click", function () {
                sendMessage(item.getAttribute("data-question"));
            });
        });
    }

    addQuickListeners();

    function addBubble(message, role) {
        var wrap = document.createElement("div");
        wrap.className = "smartpark-msg smartpark-msg-" + role;

        var bubble = document.createElement("div");
        bubble.className = "smartpark-msg-bubble";
        bubble.textContent = message;

        wrap.appendChild(bubble);
        messagesEl.appendChild(wrap);
        scrollToBottom();
    }

    function scrollToBottom() {
        messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function setTyping(on) {
        typingEl.hidden = !on;
        if (on) {
            scrollToBottom();
        }
    }

    function sendMessage(text) {
        busy = true;

        addBubble(text, "user");
        history.push({ role: "user", text: text });

        setTyping(true);

        fetch("/api/chatbot", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: text,
                history: history.slice(-6)
            })
        })
            .then(function (res) {
                return res.json().catch(function () {
                    return { success: false, response: null };
                });
            })
            .then(function (data) {
                var reply = null;

                if (data && data.success && data.response) {
                    reply = data.response;
                } else if (data && data.response) {
                    reply = data.response;
                }

                if (!reply) {
                    reply = "SmartPark AI Assistant is temporarily unavailable. " +
                        "You can still check your parking information from the dashboard.";
                }

                addBubble(reply, "bot");
                history.push({ role: "assistant", text: reply });
                if (history.length > 12) {
                    history = history.slice(-12);
                }
            })
            .catch(function () {
                addBubble(
                    "SmartPark AI Assistant is temporarily unavailable. " +
                    "You can still check your parking information from the dashboard.",
                    "bot"
                );
            })
            .finally(function () {
                setTyping(false);
                busy = false;
            });
    }
})();