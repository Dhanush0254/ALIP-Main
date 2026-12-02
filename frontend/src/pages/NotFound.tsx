import { Compass } from "lucide-react";
import { Link } from "react-router";

import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/Feedback";

export default function NotFound() {
  return (
    <div className="grid min-h-dvh place-items-center bg-background px-4">
      <EmptyState
        className="w-full max-w-md"
        icon={<Compass />}
        title="That page doesn't exist"
        description="The link may be old or mistyped."
        action={
          <>
            <Button asChild>
              <Link to="/app">Go to today's plan</Link>
            </Button>
            <Button variant="secondary" asChild>
              <Link to="/">Home</Link>
            </Button>
          </>
        }
      />
    </div>
  );
}
