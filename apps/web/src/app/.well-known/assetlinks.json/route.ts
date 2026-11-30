/**
 * Android App Links: lets the app open https://<domain>/bn|en|ar/... links directly.
 * ANDROID_PACKAGE and ANDROID_SHA256_FINGERPRINTS (comma-separated, from the EAS / Play signing key) are read
 * at request time; without fingerprints the list is empty and links simply open in the browser.
 */
export const dynamic = "force-dynamic";

export function GET() {
  const fingerprints = (process.env.ANDROID_SHA256_FINGERPRINTS ?? "").split(",").map((f) => f.trim()).filter(Boolean);
  const body = fingerprints.length
    ? [{
        relation: ["delegate_permission/common.handle_all_urls"],
        target: { namespace: "android_app", package_name: process.env.ANDROID_PACKAGE || "com.arabicacademy.app",
                  sha256_cert_fingerprints: fingerprints },
      }]
    : [];
  return Response.json(body, { headers: { "Cache-Control": "public, max-age=3600" } });
}
