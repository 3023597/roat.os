// ROAT OS: Firefox ohne Telemetrie, Absturzberichte und Datensammlung
pref("datareporting.healthreport.uploadEnabled", false);
pref("datareporting.policy.dataSubmissionEnabled", false);
pref("toolkit.telemetry.enabled", false);
pref("toolkit.telemetry.unified", false);
pref("toolkit.telemetry.archive.enabled", false);
pref("app.shield.optoutstudies.enabled", false);
pref("app.normandy.enabled", false);
pref("browser.crashReports.unsubmittedCheck.autoSubmit2", false);
pref("breakpad.reportURL", "");
pref("browser.discovery.enabled", false);
pref("dom.security.https_only_mode", true);
pref("network.trr.mode", 3);
pref("network.trr.uri", "https://dns.quad9.net/dns-query");
pref("intl.locale.requested", "de");
