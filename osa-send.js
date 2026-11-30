/* Locks details in the browser and sends them to the application system (same as /apply). */
window.osaSend = async function (data) {
  const PUBLIC_KEY = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAu71tA+PSLBQq7j+BrnyBJjew3tL/157tYaE/A6dD5L7+ohRhFiadt8qVmiyshqdmRzAZEexsPe/XKZhppn0d/23tUiu+IkH6mOU/GyESmoOvdQ2YBjdrIrMzIrqZhQ3Urk1rNU42AeTPInO9OYb0ZVZHP8yYXzgTdahUNjwKtdk/sG+17Hqej+OnRhpE2x0PRUshYa5rtJBO1wtxVMB0YQoJfX7CvK8XWe7UnZo+j4BqrAxNnLTuKASl8YOLrBoTfWY3TfupiZM8QEiTjyNGfq7hF8dkbx5aHuU+6iYMGMI+/fl00KyTfnlFTSrvAIeBLaIlpnpJ1U1i/UFa18Nj5QIDAQAB";
  const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a)));
  const der = Uint8Array.from(atob(PUBLIC_KEY), c => c.charCodeAt(0));
  const pub = await crypto.subtle.importKey("spki", der, { name: "RSA-OAEP", hash: "SHA-256" }, false, ["encrypt"]);
  const aes = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, true, ["encrypt"]);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const c = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, aes, new TextEncoder().encode(JSON.stringify(data)));
  const k = await crypto.subtle.encrypt({ name: "RSA-OAEP" }, pub, await crypto.subtle.exportKey("raw", aes));
  const body = new URLSearchParams();
  body.append("entry.874348083", btoa(JSON.stringify({ k: b64(k), iv: b64(iv), c: b64(c) })));
  await fetch("https://docs.google.com/forms/d/e/1FAIpQLScaDYfAVw-IsyX09tOCux13n64wFPp5RH4opl4gYxZepkFSnw/formResponse", { method: "POST", mode: "no-cors", body });
};
