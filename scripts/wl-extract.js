/**
 * YouTube Watch Later → Extract Video IDs
 * 
 * Extracts video IDs from Watch Later for use with the CLI.
 * 
 * Usage:
 * 1. Go to https://www.youtube.com/playlist?list=WL
 * 2. Sort by "Date added (oldest)" ← IMPORTANT!
 * 3. Scroll down to load all videos you want to process
 * 4. Open DevTools (F12) → Console
 * 5. Paste this script and press Enter
 * 6. Run: extractWL()      ← shows video IDs
 * 7. Run: extractWL(50)    ← first 50 videos
 * 8. Copy the JSON output
 * 
 * Then use CLI:
 *   yt youtube add --playlist "WL-Archive" --ids "id1,id2,id3"
 * 
 * Finally, run removeWL() to delete from Watch Later
 */

function extractWL(count = null) {
  const videos = [...document.querySelectorAll('ytd-playlist-video-renderer')];
  console.log(`📺 Found ${videos.length} videos in Watch Later`);
  
  if (videos.length === 0) {
    console.log('❌ No videos found. Make sure you scrolled to load them.');
    return [];
  }
  
  const toProcess = count ? videos.slice(0, count) : videos;
  
  const extracted = toProcess.map((video, i) => {
    const title = video.querySelector('#video-title')?.textContent?.trim() || 'Unknown';
    const link = video.querySelector('a#thumbnail')?.href || '';
    const videoId = link.match(/[?&]v=([^&]+)/)?.[1] || null;
    return { index: i + 1, videoId, title: title.substring(0, 60) };
  }).filter(v => v.videoId);
  
  console.log(`\n📋 Extracted ${extracted.length} video IDs:`);
  
  // Show first 10
  for (let i = 0; i < Math.min(10, extracted.length); i++) {
    console.log(`   ${extracted[i].index}. ${extracted[i].videoId} - ${extracted[i].title}...`);
  }
  if (extracted.length > 10) {
    console.log(`   ... and ${extracted.length - 10} more`);
  }
  
  // Output formats
  const ids = extracted.map(v => v.videoId);
  
  console.log('\n📦 Copy one of these for the CLI:\n');
  console.log('Option 1 - Comma-separated IDs:');
  console.log(ids.join(','));
  
  console.log('\nOption 2 - JSON array:');
  console.log(JSON.stringify(ids));
  
  console.log('\n💡 CLI command:');
  console.log(`yt youtube add --playlist "WL-Archive" --ids "${ids.slice(0, 5).join(',')}${ids.length > 5 ? ',... (' + (ids.length - 5) + ' more)' : ''}"`);
  
  console.log('\n🗑️  After adding to archive, run: removeWL()');
  
  // Store for removeWL
  window._wlVideoIds = ids;
  window._wlCount = ids.length;
  
  return ids;
}

async function removeWL(count = null, delay = 300) {
  const removeCount = count || window._wlCount || 5;
  
  console.log(`🗑️  Removing ${removeCount} videos from Watch Later (delay: ${delay}ms)...`);
  console.log('');
  
  let removed = 0;
  let errors = 0;
  
  for (let i = 0; i < removeCount; i++) {
    const video = document.querySelector('ytd-playlist-video-renderer');
    if (!video) {
      console.log('⚠️  No more videos in list');
      break;
    }
    
    const title = video.querySelector('#video-title')?.textContent?.trim() || 'Unknown';
    
    try {
      const menuBtn = video.querySelector('button[aria-label="Action menu"]');
      if (!menuBtn) { errors++; continue; }
      
      menuBtn.click();
      await new Promise(r => setTimeout(r, delay));
      
      // Find menu popup and items inside it
      const popup = document.querySelector('ytd-popup-container tp-yt-iron-dropdown:not([aria-hidden="true"])');
      if (!popup) {
        console.log(`⚠️  No popup found for: ${title.substring(0, 40)}...`);
        errors++;
        continue;
      }
      
      const menuItems = popup.querySelectorAll('ytd-menu-service-item-renderer');
      
      let removeClicked = false;
      
      for (const item of menuItems) {
        const text = (item.textContent || '').toLowerCase().trim();
        if (text.includes('remove from watch later') || text.includes('später ansehen')) {
          const clickTarget = item.querySelector('tp-yt-paper-item') || item;
          clickTarget.click();
          removeClicked = true;
          break;
        }
      }
      
      if (!removeClicked) {
        console.log(`⚠️  Could not remove: ${title.substring(0, 40)}...`);
        document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', keyCode: 27, bubbles: true }));
        errors++;
        continue;
      }
      
      removed++;
      if (removed % 10 === 0 || removed === removeCount) {
        console.log(`✅ [${removed}/${removeCount}] Removed: "${title.substring(0, 40)}..."`);
      }
      await new Promise(r => setTimeout(r, delay));
      
    } catch (e) {
      console.log(`❌ Error: ${title.substring(0, 40)}...`, e);
      errors++;
    }
  }
  
  console.log('');
  console.log(`✅ Done! Removed ${removed} videos from Watch Later`);
  if (errors > 0) console.log(`   Errors: ${errors}`);
}

// Show help on load
console.log('📦 WL Extract & Remove loaded!');
console.log('');
console.log('Step 1: Extract video IDs');
console.log('   extractWL()      ← all videos');
console.log('   extractWL(50)    ← first 50 videos');
console.log('');
console.log('Step 2: Add to archive via CLI');
console.log('   yt add --playlist "WL-Archive" --file videos.json');
console.log('');
console.log('Step 3: Remove from Watch Later');
console.log('   removeWL()       ← removes same count as extracted');
console.log('   removeWL(10)     ← removes 10 videos');
console.log('');
console.log('Debug:');
console.log('   debugMenu()      ← inspect menu structure');


async function debugMenu() {
  const video = document.querySelector('ytd-playlist-video-renderer');
  if (!video) { 
    console.log('❌ Kein Video gefunden. Bist du auf der WL-Seite?'); 
    return; 
  }
  
  const title = video.querySelector('#video-title')?.textContent?.trim();
  console.log('📺 Video:', title?.substring(0, 50));
  
  const menuBtn = video.querySelector('button[aria-label="Action menu"]');
  if (!menuBtn) { 
    console.log('❌ Kein Menu-Button gefunden'); 
    return; 
  }
  
  console.log('🖱️  Klicke Menu...');
  menuBtn.click();
  await new Promise(r => setTimeout(r, 600));
  
  // Check popup container
  const popup = document.querySelector('ytd-popup-container tp-yt-iron-dropdown:not([aria-hidden="true"])');
  console.log('📦 Popup gefunden:', !!popup);
  
  if (popup) {
    const items = popup.querySelectorAll('ytd-menu-service-item-renderer');
    console.log(`📋 Menu-Items (ytd-menu-service-item-renderer): ${items.length}`);
    items.forEach((item, i) => {
      console.log(`   ${i}: "${item.textContent?.trim().substring(0, 50)}"`);
    });
    
    const navItems = popup.querySelectorAll('ytd-menu-navigation-item-renderer');
    console.log(`📋 Nav-Items (ytd-menu-navigation-item-renderer): ${navItems.length}`);
    navItems.forEach((item, i) => {
      console.log(`   ${i}: "${item.textContent?.trim().substring(0, 50)}"`);
    });
  } else {
    // Fallback: check global
    console.log('⚠️  Kein Popup - checke globale Selektoren...');
    const globalItems = document.querySelectorAll('tp-yt-paper-listbox ytd-menu-service-item-renderer');
    console.log(`📋 Global Menu-Items: ${globalItems.length}`);
    globalItems.forEach((item, i) => {
      console.log(`   ${i}: "${item.textContent?.trim().substring(0, 50)}"`);
    });
  }
  
  // Close menu
  console.log('🔚 Schließe Menu...');
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', keyCode: 27, bubbles: true }));
};
