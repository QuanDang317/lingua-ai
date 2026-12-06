import { NextRequest, NextResponse } from "next/server";

/**
 * Server-side neural TTS endpoint is an unconfigured experimental stub.
 * Client pronunciation uses the browser Web Speech API (`window.speechSynthesis`).
 */
export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const text = (searchParams.get("text") || "").trim();
  if (!text) {
    return NextResponse.json(
      { status: "bad_request", detail: "Text parameter is required." },
      { status: 400 }
    );
  }

  return NextResponse.json(
    {
      status: "experimental_stub",
      available: false,
      detail:
        "Server-side TTS provider is not configured; browser Web Speech API is used client-side.",
    },
    { status: 501 }
  );
}
