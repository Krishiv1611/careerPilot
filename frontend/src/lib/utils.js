import { clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

const merge = extendTailwindMerge({
    extend: {
        theme: {
            text: ["display-xl", "display", "title-1", "title-2", "title-3", "body-lg", "body", "callout", "footnote", "caption"],
        },
    },
});

export function cn(...inputs) {
    return merge(clsx(inputs));
}
