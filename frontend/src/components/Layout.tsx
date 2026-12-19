import { useLocation } from "react-router-dom";
import React from "react";
import { Footer } from "./Footer";
import { Navbar } from "./Navbar";
import { SignInModal } from "./SignInModal";

export function Layout({ children }: { children: React.ReactNode }) {
  if (useLocation().pathname.startsWith("/studio")) return <>{children}</>;
  return (
    <div className="flex min-h-screen flex-col bg-[#FAF7F0] text-[#29231F]">
      <Navbar />
      <main className="flex-1">{children}</main>
      <Footer />
      <SignInModal />
    </div>
  );
}
