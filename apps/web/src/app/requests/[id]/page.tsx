import { Suspense } from "react";

import { LoadingRows } from "@/components/query-state";

import { RequestDetail } from "./request-detail";

// With cacheComponents, the [id] param is unknown at prerender time, so useParams suspends:
// the Suspense boundary is required or the build fails.
export default function RequestDetailPage() {
  return (
    <Suspense fallback={<LoadingRows />}>
      <RequestDetail />
    </Suspense>
  );
}
