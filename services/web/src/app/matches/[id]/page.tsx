import { Suspense } from "react";
import { MatchRadarClient } from "@/components/MatchRadarClient";

async function MatchRadarLoader({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <MatchRadarClient matchId={id} />;
}

export default function MatchRadarPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-zinc-400">Loading radar...</div>}>
      <MatchRadarLoader params={params} />
    </Suspense>
  );
}
