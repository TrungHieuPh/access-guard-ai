import { FileText, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import type { AiExplanation } from "@/lib/types";

export function AiExplanationCard({ explanation }: { explanation: AiExplanation | null }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="size-4" />
          Giải thích của AI
        </CardTitle>
        <CardDescription>
          AI chỉ diễn giải rủi ro theo policy. Chặn hay cho phép do Rule Engine và IT_ADMIN quyết định.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        {explanation ? (
          <>
            <p className="leading-relaxed whitespace-pre-line">{explanation.summary}</p>
            {explanation.recommendations.length > 0 && (
              <div className="flex flex-col gap-1">
                <h3 className="text-xs font-medium text-muted-foreground">Khuyến nghị</h3>
                <ul className="flex list-disc flex-col gap-1 pl-5">
                  {explanation.recommendations.map((recommendation) => (
                    <li key={recommendation}>{recommendation}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        ) : (
          <p className="text-muted-foreground">Không có rủi ro cần giải thích.</p>
        )}
      </CardContent>
      {explanation && explanation.citations.length > 0 && (
        <CardFooter className="flex-wrap gap-1.5">
          {explanation.citations.map((citation) => (
            <Badge key={citation} variant="outline">
              <FileText data-icon="inline-start" />
              {citation}
            </Badge>
          ))}
        </CardFooter>
      )}
    </Card>
  );
}
