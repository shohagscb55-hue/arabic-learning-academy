import type { MetadataRoute } from "next";

import { absolute } from "@/lib/site";

export const dynamic = "force-dynamic"; // SITE_URL is read at request time, not frozen at build

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [{
      userAgent: "*",
      allow: ["/bn", "/en", "/ar", "/media/audio/"],
      // Personal learning area and API: nothing to index there.
      disallow: ["/api/", "/dashboard", "/start", "/lessons", "/courses", "/saudi", "/culture", "/madinah", "/bayna-yadayk", "/practice", "/progress", "/settings", "/vocabulary", "/revision", "/cms",
                 "/exams", "/ai-teacher", "/youtube", "/listening", "/speaking"],
    }],
    sitemap: absolute("/sitemap.xml"),
  };
}
