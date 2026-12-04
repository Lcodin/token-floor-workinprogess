import type { Metadata } from "next";
import { EnginePage } from "./EnginePage";

export const metadata: Metadata = { title: "The engine — TOKEN-FLOOR" };

export default function Engine() {
  return <EnginePage />;
}
