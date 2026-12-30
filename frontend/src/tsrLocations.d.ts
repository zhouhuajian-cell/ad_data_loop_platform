export function signCaption(frame: any,obj: any,index: number,side: string): {text:string;left:boolean;mismatch:boolean};
export function signMeaning(obj: any,side: string):string;
export function signArea(frame:any):Record<string,number>;
export function viewerScreen(el:HTMLElement|null,active:{value:boolean}):Promise<void>;
