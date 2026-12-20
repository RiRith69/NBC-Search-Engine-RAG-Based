"use client";
import * as Primitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { Button } from "./button";
import type { ReactNode } from "react";

export const Dialog = Primitive.Root;
export const DialogTrigger = Primitive.Trigger;
export function DialogContent({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  return (
    <Primitive.Portal>
      <Primitive.Overlay className="fixed inset-0 z-40 bg-black/30 backdrop-blur-xs" />
      <Primitive.Content className="modal">
        <div className="flex items-center justify-between">
          <Primitive.Title className="text-xl font-semibold">
            {title}
          </Primitive.Title>
          <Primitive.Close asChild>
            <Button variant="ghost" size="icon" aria-label="Close dialog">
              <X size={18} />
            </Button>
          </Primitive.Close>
        </div>
        <Primitive.Description className="mb-6 mt-1 text-sm text-muted-foreground">
          {subtitle}
        </Primitive.Description>
        {children}
      </Primitive.Content>
    </Primitive.Portal>
  );
}
