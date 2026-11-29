import { Suspense } from "react";

import { AuthForm } from "../auth-form";

export const metadata = { title: "লগইন" };

export default function LoginPage() {
  return (
    <Suspense>
      <AuthForm mode="login" />
    </Suspense>
  );
}
