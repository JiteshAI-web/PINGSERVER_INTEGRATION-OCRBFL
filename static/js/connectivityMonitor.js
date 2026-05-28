(function () {
    const slowDeviceThresholdMs = 2500;
    const checkIntervalMs = 60000;
    const restoredMessageMs = 3500;
    let banner;
    let hadConnectivityIssue = false;
    let restoredMessageTimer;

    function ensureBanner() {
        if (banner) {
            return banner;
        }

        banner = document.createElement("div");
        banner.id = "connectivity-status-banner";
        banner.style.cssText = [
            "position:fixed",
            "left:12px",
            "right:12px",
            "bottom:12px",
            "z-index:99999",
            "display:none",
            "padding:10px 12px",
            "border-radius:6px",
            "font:14px/1.4 Arial,sans-serif",
            "box-shadow:0 6px 20px rgba(0,0,0,0.18)"
        ].join(";");
        document.body.appendChild(banner);
        return banner;
    }

    function setBannerStyle(element, type) {
        if (type === "success") {
            element.style.background = "#ecfdf5";
            element.style.border = "1px solid #6ee7b7";
            element.style.color = "#064e3b";
            return;
        }

        element.style.background = "#fff7ed";
        element.style.border = "1px solid #fdba74";
        element.style.color = "#7c2d12";
    }

    function showBanner(message, type) {
        if (type !== "success") {
            return;
        }
        const element = ensureBanner();
        element.textContent = message;
        setBannerStyle(element, type);
        element.style.display = "block";
    }

    function hideBanner() {
        if (banner) {
            banner.style.display = "none";
        }
    }

    function showConnectionRestored() {
        if (!hadConnectivityIssue) {
            hideBanner();
            return;
        }

        hadConnectivityIssue = false;
        showBanner("Connection restored.", "success");
        window.clearTimeout(restoredMessageTimer);
        restoredMessageTimer = window.setTimeout(hideBanner, restoredMessageMs);
    }

    function summarizeServerIssue(status) {
        if (!status || !Array.isArray(status.results)) {
            return "Server connection check failed. Please try again.";
        }

        const failed = status.results.filter(function (result) {
            return !result.ok;
        });

        if (!failed.length) {
            return "";
        }

        return failed.map(function (result) {
            if (result.slow) {
                return result.name + " is slow";
            }
            if (result.status_code) {
                return result.name + " returned " + result.status_code;
            }
            return result.name + " connection failed";
        }).join(", ");
    }

    async function checkConnectivity() {
        const start = performance.now();

        try {
            const response = await fetch("/health", {
                cache: "no-store",
                credentials: "same-origin"
            });
            const deviceElapsedMs = performance.now() - start;
            const status = await response.json();
            const serverIssue = summarizeServerIssue(status);

            window.dispatchEvent(new CustomEvent("connectivity:status", {
                detail: {
                    deviceOk: response.ok,
                    deviceSlow: deviceElapsedMs > slowDeviceThresholdMs,
                    deviceElapsedMs: deviceElapsedMs,
                    serverOk: status.ok,
                    serverStatus: status
                }
            }));

            if (deviceElapsedMs > slowDeviceThresholdMs) {
                hadConnectivityIssue = true;
                window.clearTimeout(restoredMessageTimer);
                showBanner("Your device internet is slow. Please try again.");
                return;
            }

            if (!response.ok || serverIssue) {
                hadConnectivityIssue = true;
                window.clearTimeout(restoredMessageTimer);
                showBanner("Server connection issue: " + (serverIssue || "please try again."));
                return;
            }

            showConnectionRestored();
        } catch (error) {
            window.dispatchEvent(new CustomEvent("connectivity:status", {
                detail: {
                    deviceOk: false,
                    deviceSlow: false,
                    error: error.message
                }
            }));
            hadConnectivityIssue = true;
            window.clearTimeout(restoredMessageTimer);
            showBanner("Your device cannot reach the server. Please check internet connection.");
        }
    }

    window.checkProjectConnectivity = checkConnectivity;

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", checkConnectivity);
    } else {
        checkConnectivity();
    }

    window.addEventListener("online", checkConnectivity);
    window.addEventListener("focus", checkConnectivity);
    setInterval(checkConnectivity, checkIntervalMs);
})();
