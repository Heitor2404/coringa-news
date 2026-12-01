/** Editorial timing is not speech measurement. Only integral still-image
 * private proof with a text probe; never audio, publication or legacy mode. */
type Shot={documentary_atlas_layout?:boolean;documentary_atlas_taiwan?:boolean;type:string;asset?:string;photo_framing?:string;photo_crop_preview?:unknown;documentary_static_reveal?:unknown;documentary_comparison_panel?:unknown;documentary_chart_trial?:unknown;start:number;end:number};
type Caption={start:number;end:number;words:{w:string}[]};
export function staticMapCaptionQA(p:{preview:boolean;private_review_only:boolean;legacyQA:boolean;scene_narration_asset?:string;cad_narration_asset?:string;documentary_media_preview:boolean;documentary_text_probe:boolean;shots:Shot[];documentary_captions?:Caption[];allowCanonicalAtlas?:boolean}):boolean{
 if(!p.preview||!p.private_review_only||p.legacyQA||p.scene_narration_asset||p.cad_narration_asset||!p.documentary_media_preview||!p.documentary_text_probe||!p.shots.length||!p.documentary_captions?.length)return false;
 if(!p.shots.every(s=>(p.allowCanonicalAtlas===true&&s.type==='atlas_map'&&s.documentary_atlas_layout===true&&s.documentary_atlas_taiwan===true&&/^film_editorial\/[a-f0-9]{64}\.mp4$/.test(s.asset||''))||s.type==='photo'&&s.photo_framing==='integral'&&/^film_editorial\/[a-f0-9]{64}\.(jpg|png|webp)$/.test(s.asset||'')&&!s.photo_crop_preview&&!s.documentary_static_reveal&&!s.documentary_comparison_panel&&!s.documentary_chart_trial))return false;
 return p.documentary_captions.every(c=>Number.isFinite(c.start)&&Number.isFinite(c.end)&&c.end>c.start&&c.words.length>0&&c.words.every(w=>typeof w.w==='string'&&w.w.trim().length>0)&&p.shots.some(s=>c.start>=s.start-1e-6&&c.end<=s.end+1e-6));
}
